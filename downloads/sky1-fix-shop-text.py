"""Fix CLE shop prompts in a Japanese Trails in the Sky 1st Chapter text table."""

import argparse
import struct
from pathlib import Path


HEADER_SIZE = 0x58
COUNT_OFFSET = 0x54
ENTRY = struct.Struct("<QQ")
ITEM = "<C9><I%d></C><c060>%s</c>"
FIXES = {
    "TXT_SHOP_BUY_CHECK": (
        f"{ITEM}を%d個\n<c833>%dミラ</c>で購入しますか？",
        f"<c833>%dミラ</c>で%d個\n{ITEM}を購入しますか？",
    ),
    "TXT_SHOP_SELL_CHECK": (
        f"{ITEM}を%d個\n<c833>%dミラ</c>で売却しますか？",
        f"<c833>%dミラ</c>で%d個\n{ITEM}を売却しますか？",
    ),
    "TXT_SHOP_TRADE_CHECK": (
        f"{ITEM}を%d個\n交換しますか？",
        f"%d個\n{ITEM}を交換しますか？",
    ),
}


def patch_table(data):
    if (
        len(data) < HEADER_SIZE
        or data[:4] != b"#TBL"
        or not data.startswith(b"TextTableData\0", 8)
    ):
        raise ValueError("输入文件不是受支持的 TextTableData 文本表。")

    count = struct.unpack_from("<I", data, COUNT_OFFSET)[0]
    strings_start = HEADER_SIZE + count * ENTRY.size
    if strings_start > len(data):
        raise ValueError("条目索引超出文件范围。")

    def read_string(offset):
        if not strings_start <= offset < len(data):
            raise ValueError("字符串偏移超出文件范围。")
        end = data.find(b"\0", offset)
        if end < 0:
            raise ValueError("字符串缺少结束符。")
        return data[offset:end].decode("utf-8")

    index = bytearray()
    strings = bytearray()
    seen = set()
    for entry_offset in range(HEADER_SIZE, strings_start, ENTRY.size):
        id_offset, text_offset = ENTRY.unpack_from(data, entry_offset)
        key, text = read_string(id_offset), read_string(text_offset)
        if key in FIXES:
            original, corrected = FIXES[key]
            if key in seen or text != original:
                raise ValueError(f"{key} 与预期的原日文条目不一致，未生成修复文件。")
            text = corrected
            seen.add(key)

        new_id_offset = strings_start + len(strings)
        strings.extend(key.encode("utf-8") + b"\0")
        new_text_offset = strings_start + len(strings)
        strings.extend(text.encode("utf-8") + b"\0")
        index.extend(ENTRY.pack(new_id_offset, new_text_offset))

    missing = FIXES.keys() - seen
    if missing:
        raise ValueError(f"缺少商店提示条目：{', '.join(sorted(missing))}")

    return data[:HEADER_SIZE] + index + strings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="从日文版 PAC 解包出的原始 t_text.tbl")
    parser.add_argument("output", type=Path, help="修复后的新文件路径")
    args = parser.parse_args()

    try:
        result = patch_table(args.source.read_bytes())
        with args.output.open("xb") as output:
            output.write(result)
    except (OSError, ValueError) as error:
        parser.exit(1, f"修复失败：{error}\n")

    print(f"已修复购买、出售和交换提示：{args.output}")


if __name__ == "__main__":
    main()
