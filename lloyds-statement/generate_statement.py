#!/usr/bin/env python3
"""
Lloyds Bank Statement Generator CLI.
Generate pixel-perfect Lloyds bank statements from JSON.
"""

import argparse
import sys
import os
import json

from statement_generator import LloydsStatementGenerator, Statement
from extract_statement import extract_statement_data

def main():
    parser = argparse.ArgumentParser(description="Generate pixel-perfect Lloyds PDF statements from JSON.")
    parser.add_argument("-i", "--input", help="Path to input JSON statement data")
    parser.add_argument("-o", "--output", help="Path to output PDF file (or JSON file when extracting)")
    parser.add_argument("-e", "--extract", help="Path to an existing Lloyds PDF statement to extract to JSON")
    parser.add_argument("-s", "--sample", action="store_true", help="Generate sample statements from included sample JSON files")

    args = parser.parse_args()

    if args.extract:
        out_json = args.output or (os.path.splitext(args.extract)[0] + ".json")
        print(f"Extracting data from {args.extract} -> {out_json}...")
        data = extract_statement_data(args.extract)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Successfully extracted {len(data['transactions'])} transactions to {out_json}")
        return

    if args.sample:
        gen = LloydsStatementGenerator()
        samples = [
            ("sample_nov_2025.json", "output_sample_nov_2025.pdf"),
        ]
        for inp, outp in samples:
            if os.path.exists(inp):
                print(f"Generating sample {inp} -> {outp}...")
                gen.generate_file(inp, outp)
                print(f"Created {outp}")
        return

    if not args.input:
        parser.print_help()
        sys.exit(1)

    out_pdf = args.output or (os.path.splitext(args.input)[0] + ".pdf")
    gen = LloydsStatementGenerator()
    print(f"Generating statement from {args.input} -> {out_pdf}...")
    gen.generate_file(args.input, out_pdf)
    print(f"Successfully created {out_pdf}!")

if __name__ == "__main__":
    main()
