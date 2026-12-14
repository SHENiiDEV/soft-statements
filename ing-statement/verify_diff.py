import pymupdf
from PIL import Image, ImageChops, ImageStat
import sys, os

def compare_pages(pdf_orig, pdf_gen, page_idx=0, out_dir="diff_results"):
    os.makedirs(out_dir, exist_ok=True)
    doc_o = pymupdf.open(pdf_orig)
    doc_g = pymupdf.open(pdf_gen)
    
    if page_idx >= len(doc_o):
        print(f"Error: Original PDF only has {len(doc_o)} pages, cannot compare page {page_idx+1}")
        return None
    if page_idx >= len(doc_g):
        print(f"Error: Generated PDF only has {len(doc_g)} pages, cannot compare page {page_idx+1}")
        return None

    pix_o = doc_o[page_idx].get_pixmap(dpi=150)
    pix_g = doc_g[page_idx].get_pixmap(dpi=150)
    
    im_o = Image.frombytes("RGB", [pix_o.width, pix_o.height], pix_o.samples)
    im_g = Image.frombytes("RGB", [pix_g.width, pix_g.height], pix_g.samples)
    
    diff = ImageChops.difference(im_o, im_g)
    stat = ImageStat.Stat(diff)
    mean_diff = stat.mean
    max_diff = stat.extrema
    print(f"--- Страница {page_idx+1} ---")
    print(f"Среднее расхождение пикселей (0.0 = идеал): {mean_diff}")
    
    # Сохраняем коллаж [Оригинал | Генерация | Разница (усиленная)]
    diff_boost = diff.point(lambda p: min(255, p * 5))
    collage = Image.new("RGB", (im_o.width * 3, im_o.height))
    collage.paste(im_o, (0, 0))
    collage.paste(im_g, (im_o.width, 0))
    collage.paste(diff_boost, (im_o.width * 2, 0))
    collage_path = os.path.join(out_dir, f"diff_page_{page_idx+1}.png")
    collage.save(collage_path)
    print(f"Коллаж сохранен: {collage_path}")
    return mean_diff

if __name__ == "__main__":
    orig = sys.argv[1] if len(sys.argv) > 1 else "samples/ing_statement_sample.pdf"
    gen = sys.argv[2] if len(sys.argv) > 2 else "output.pdf"
    pages = [int(p) - 1 for p in sys.argv[3:]] if len(sys.argv) > 3 else [0]
    for p in pages:
        compare_pages(orig, gen, p)
