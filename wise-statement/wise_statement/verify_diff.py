"""Stage 6 Verification: Pixel-by-pixel diff engine and visual comparison."""

import os
from typing import Dict, Any, Optional
import pymupdf
from PIL import Image, ImageChops, ImageStat


def compare_pages(
    pdf_orig: str,
    pdf_gen: str,
    page_idx: int = 0,
    dpi: int = 150,
    diff_boost_factor: int = 5,
    save_collage_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Renders corresponding pages from original and generated PDFs at specified DPI,
    computes sub-pixel differences and generates a visual 3-column collage.
    """
    doc_o = pymupdf.open(pdf_orig)
    doc_g = pymupdf.open(pdf_gen)

    if page_idx >= len(doc_o):
        raise IndexError(f"Page index {page_idx} out of range for original doc ({len(doc_o)} pages)")
    if page_idx >= len(doc_g):
        raise IndexError(f"Page index {page_idx} out of range for generated doc ({len(doc_g)} pages)")

    pix_o = doc_o[page_idx].get_pixmap(dpi=dpi)
    pix_g = doc_g[page_idx].get_pixmap(dpi=dpi)

    width = min(pix_o.width, pix_g.width)
    height = min(pix_o.height, pix_g.height)

    im_o = Image.frombytes("RGB", [pix_o.width, pix_o.height], pix_o.samples).crop((0, 0, width, height))
    im_g = Image.frombytes("RGB", [pix_g.width, pix_g.height], pix_g.samples).crop((0, 0, width, height))

    diff = ImageChops.difference(im_o, im_g)
    stat = ImageStat.Stat(diff)
    mean_diff = stat.mean
    percentage_diff = (sum(mean_diff) / (3.0 * 255.0)) * 100.0

    # Save visual collage
    if save_collage_path is None:
        save_collage_path = f"diff_page_{page_idx + 1}.png"

    diff_boost = diff.point(lambda p: min(255, p * diff_boost_factor))
    collage = Image.new("RGB", (width * 3, height))
    collage.paste(im_o, (0, 0))
    collage.paste(im_g, (width, 0))
    collage.paste(diff_boost, (width * 2, 0))
    collage.save(save_collage_path)

    result = {
        "page_index": page_idx,
        "page_number": page_idx + 1,
        "dpi": dpi,
        "dimensions": (width, height),
        "channel_mean_diff": mean_diff,
        "diff_percentage": percentage_diff,
        "collage_path": save_collage_path,
        "is_pixel_perfect": percentage_diff < 2.0
    }
    return result


def compare_all_pages(
    pdf_orig: str,
    pdf_gen: str,
    dpi: int = 150,
    output_dir: str = "diff_results"
) -> Dict[str, Any]:
    """Compares all pages between two PDFs and prints a comprehensive report."""
    os.makedirs(output_dir, exist_ok=True)
    doc_o = pymupdf.open(pdf_orig)
    doc_g = pymupdf.open(pdf_gen)
    num_pages = min(len(doc_o), len(doc_g))

    results = []
    print(f"\n{'='*60}")
    print(f"PIXEL DIFF VERIFICATION (DPI={dpi})")
    print(f"Original:  {pdf_orig} ({len(doc_o)} pages)")
    print(f"Generated: {pdf_gen} ({len(doc_g)} pages)")
    print(f"{'='*60}")

    for idx in range(num_pages):
        collage_name = os.path.join(output_dir, f"diff_page_{idx + 1}.png")
        r = compare_pages(pdf_orig, pdf_gen, idx, dpi=dpi, save_collage_path=collage_name)
        results.append(r)
        status = "PASSED (<2%)" if r["is_pixel_perfect"] else "CHECK"
        print(f"Page {r['page_number']:2d}: diff = {r['diff_percentage']:.2f}% | mean = {[round(x, 2) for x in r['channel_mean_diff']]} | {status}")

    avg_diff = sum(r["diff_percentage"] for r in results) / len(results) if results else 0.0
    print(f"{'='*60}")
    print(f"AVERAGE DIFF ACROSS {num_pages} PAGES: {avg_diff:.2f}%")
    print(f"{'='*60}\n")

    return {
        "num_pages": num_pages,
        "average_diff": avg_diff,
        "pages": results
    }
