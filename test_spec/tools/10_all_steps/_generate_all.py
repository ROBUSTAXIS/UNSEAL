"""08_translate: 全テストドキュメントの前提環境を一括生成"""

import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
GENERATE_BASE = SCRIPT_DIR / "_generate_base.bat"

DOCUMENTS = [
    ("ADA290344", "技術資料", "歯車工学"),
    ("layout_test_doc_01", "技術レポート", "ガスタービン冷却技術"),
    ("layout_test_doc_02", "技術資料", ""),
    ("layout_test_doc_03", "", ""),
]


def main():
    for doc_name, doc_type, domain in DOCUMENTS:
        args = [str(GENERATE_BASE), doc_name]
        if doc_type:
            args.append(doc_type)
        if domain:
            args.append(domain)

        print(f"\n{'=' * 50}")
        print(f"Generating: {doc_name}")
        print(f"  type: {doc_type or '(empty)'}")
        print(f"  domain: {domain or '(empty)'}")
        print(f"{'=' * 50}\n")

        result = subprocess.run(args, shell=True)
        if result.returncode != 0:
            print(f"\n[ERROR] Failed: {doc_name} (exit code {result.returncode})")
            sys.exit(result.returncode)

    print("\n==================================================")
    print("All 10_all_steps done.")
    print("==================================================")


if __name__ == "__main__":
    main()
