"""Raster or PDF input to an evidence manifest, not MusicXML."""
from argparse import ArgumentParser
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from PIL import Image
from .vision import detect_staffs, barline_candidates, filled_head_candidates
from .layout import analyze_page, section_candidates, page_layout_record
from .opening import locate_opening, opening_record

def analyze_document(paths, output: Path, *, skip_staff_spaces: float = 0.0):
    output.mkdir(parents=True,exist_ok=True)
    records=[]
    layouts=[]
    for number,path in enumerate(paths,1):
        with Image.open(path) as image:
            staffs=detect_staffs(image)
            layouts.append(analyze_page(image,number,staffs))
            for i,staff in enumerate(staffs,1):
                crop=f"p{number:03d}-staff-{i:02d}.png"
                image.crop(staff.crop).save(output/crop)
                records.append({"page":number, "image":crop, "staff":asdict(staff),
                                "barlines":barline_candidates(image,staff),
                                "opening":opening_record(locate_opening(image,staff)),
                                "filled_heads":[asdict(c) for c in filled_head_candidates(
                                    image,staff,skip_staff_spaces)]})
    return {"staffs":records,"page_layouts":[page_layout_record(p) for p in layouts],
            "section_candidates":section_candidates(layouts)}

def analyze_pages(paths, output: Path, *, skip_staff_spaces: float = 0.0):
    """Compatibility helper returning the staff records only."""
    return analyze_document(paths,output,skip_staff_spaces=skip_staff_spaces)["staffs"]

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--dpi",type=int,default=240)
    parser.add_argument("--skip-staff-spaces",type=float,default=0.0)
    args=parser.parse_args()
    if args.dpi<=0 or args.skip_staff_spaces<0:
        parser.error("DPI must be positive; skip must be nonnegative")
    with tempfile.TemporaryDirectory() as temp:
        if args.source.suffix.lower()==".pdf":
            subprocess.run(["pdftoppm","-r",str(args.dpi),"-png",
                            str(args.source),str(Path(temp)/"page")],check=True)
            pages=sorted(Path(temp).glob("page-*.png"),key=lambda p:int(p.stem.split("-")[-1]))
        else:
            pages=[args.source]
        document=analyze_document(pages,args.output,skip_staff_spaces=args.skip_staff_spaces)
    result={"schema_version":3,"source_sha256":hashlib.sha256(args.source.read_bytes()).hexdigest(),
            "coordinate_system":"input raster page, pixels, top left",
            "pdf_dpi":args.dpi if args.source.suffix.lower()==".pdf" else None,
            "skip_staff_spaces":args.skip_staff_spaces,**document,
            "limitations":"Geometric evidence candidates only; no symbolic transcription."}
    (args.output/"manifest.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(f"Extracted {len(document['staffs'])} staff regions")

if __name__=="__main__":
    main()
