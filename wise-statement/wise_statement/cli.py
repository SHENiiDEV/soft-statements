"""Command-line interface for generating and verifying Wise statements."""

import argparse
import json
import sys
from .generator import create_statement_from_dict, generate_statement
from .verify_diff import compare_all_pages


def main():
    parser = argparse.ArgumentParser(description="Pixel-Perfect Wise Bank Statement Generator & Diff Verifier")
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Generate command
    gen_parser = subparsers.add_parser("generate", help="Generate a statement from JSON input")
    gen_parser.add_argument("-i", "--input", required=True, help="Path to input JSON data file")
    gen_parser.add_argument("-o", "--output", default="statement.pdf", help="Output PDF file path")

    # Verify diff command
    diff_parser = subparsers.add_parser("verify", help="Compare original and generated statements pixel-by-pixel")
    diff_parser.add_argument("orig", help="Path to original PDF")
    diff_parser.add_argument("gen", help="Path to generated PDF")
    diff_parser.add_argument("--dpi", type=int, default=150, help="Rendering DPI (default: 150)")
    diff_parser.add_argument("--outdir", default="diff_results", help="Directory for diff images")

    args = parser.parse_args()

    if args.command == "generate":
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
        stmt = create_statement_from_dict(data)
        generate_statement(stmt, args.output)
        print(f"Statement generated successfully: {args.output}")

    elif args.command == "verify":
        compare_all_pages(args.orig, args.gen, dpi=args.dpi, output_dir=args.outdir)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
