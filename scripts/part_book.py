"""Offline parts index, lookup and optional illustrated PDF. No stage approvals."""
from pathlib import Path
import sys
import json
import argparse

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "character3d"))
import guide_index as guide


def inventory(source):
    book = json.loads(source.read_text(encoding="utf-8-sig"))
    pages = guide.from_book(book)
    if len(pages)<2:
        raise ValueError("Add at least one parts page")
    assets = (source.parent/"assets").resolve()
    images = {}
    for page in pages:
        if not page["figures"]:
            raise ValueError(f'Missing figures for {page["id"]}')
        for fig in page["figures"]:
            name = fig["file"]
            path = (assets/name).resolve(strict=True)
            if not path.is_relative_to(assets) or not path.is_file():
                raise ValueError("Keep guide images inside assets/")
            if name not in images:
                images[name] = guide.fingerprint(path)
    return book,images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    p = parser.add_subparsers(dest="mode", required=True)
    for mode in ("index","pdf","find"):
        s = p.add_parser(mode)
        s.add_argument("source",type=Path)
        if mode=="find":
            s.add_argument("terms",nargs="*")
            s.add_argument("--id")
            s.add_argument("--page",type=int)
            s.add_argument("--limit",type=int,default=6)
        else:
            s.add_argument("out",type=Path)
    a=parser.parse_args()
    src=a.source.resolve(strict=True)
    if a.mode=="find":
        data=json.loads(src.read_text(encoding="utf-8-sig"))
        if data.get("images"):
            book=(src.parent/data["source"]).resolve()
            if inventory(book)[1]!=data["images"]:
                raise ValueError("A source image changed. Review the current assets and rebuild the index.")
        return guide.find(src,a.terms,key=a.id,page=a.page,limit=a.limit)
    out=a.out.resolve()
    if out.is_relative_to(ROOT.parent) or out.exists():
        raise FileExistsError("Use a new output directory outside the skill")
    if src.suffix.lower()==".pdf" and a.mode=="index":
        return guide.write_index(src,out/"guide.index.json")
    if src.suffix.lower()!=".json" or src.name.endswith(".index.json"):
        raise ValueError("Provide a book.json")
    book,images=inventory(src)
    if a.mode=="index":
        out.mkdir(parents=True)
        index=out/"book.index.json"
        result=guide.write_index(src,index)
        data=json.loads(index.read_text(encoding="utf-8"))
        data["images"]=images
        index.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return result
    if not book.get("approved_sources") or not book.get("model_source") or not book.get("edition"):
        raise ValueError("Only publish a reviewed edition with model_source and approved_sources")
    from build_guide import build
    data=build(book,src.parent)
    if inventory(src)!=(book,images):
        raise ValueError("Sources changed during layout")
    out.mkdir(parents=True)
    pdf=out/"guide.pdf"
    pdf.write_bytes(data)
    return dict(pdf=str(pdf),**guide.write_index(pdf,out/"guide.index.json",book=book))


if __name__=="__main__":
    print(json.dumps(main(),ensure_ascii=False,indent=2))
