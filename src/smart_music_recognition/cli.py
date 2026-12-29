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

def analyze_geometry_document(paths,output:Path,*,target_spacing=12.0,margin_spaces=4.0):
    """Experimental staff-local rectification; no system or event decoding."""
    from .staff_geometry import detect_staff_geometry,rectify_staff
    output.mkdir(parents=True,exist_ok=True)
    records=[];pages=[]
    for number,path in enumerate(paths,1):
        with Image.open(path) as image:
            gs=detect_staff_geometry(image)
            pages.append({"page":number,"source_size":image.size,"staff_candidates":len(gs)})
            for i,g in enumerate(gs,1):
                r=rectify_staff(image,g,target_spacing=target_spacing,margin_spaces=margin_spaces)
                crop=f"p{number:03d}-rectified-staff-{i:02d}.png"
                r.image.save(output/crop)
                records.append({"page":number,"image":crop,"source_geometry":asdict(g),
                    "normalized_staff":asdict(r.staff),"rectification":{
                        "target_spacing":r.mapping.target_spacing,
                        "margin_spaces":r.mapping.margin_spaces,
                        "scale_x":r.mapping.scale_x,
                        "mapping":"piecewise-linear staff top/spacing; local edge tangent"
                    }})
    return {"staffs":records,"pages":pages}


def analyze_pages(paths, output: Path, *, skip_staff_spaces: float = 0.0):
    """Compatibility helper returning the staff records only."""
    return analyze_document(paths,output,skip_staff_spaces=skip_staff_spaces)["staffs"]

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--dpi",type=int,default=240)
    parser.add_argument("--skip-staff-spaces",type=float,default=0.0)
    parser.add_argument("--trace-staff-geometry",action="store_true",
                        help="experimental local staff tracing and rectified crops only")
    parser.add_argument("--normalized-spacing",type=float,default=12.0)
    args=parser.parse_args()
    if not 3<=args.normalized_spacing<=64:
        parser.error("normalized spacing must be in [3,64]")
    if args.trace_staff_geometry and args.skip_staff_spaces:
        parser.error("prefix skip applies only to the clean-page detector")
    if args.dpi<=0 or args.skip_staff_spaces<0:
        parser.error("DPI must be positive; skip must be nonnegative")
    with tempfile.TemporaryDirectory() as temp:
        if args.source.suffix.lower()==".pdf":
            subprocess.run(["pdftoppm","-r",str(args.dpi),"-png",
                            str(args.source),str(Path(temp)/"page")],check=True)
            pages=sorted(Path(temp).glob("page-*.png"),key=lambda p:int(p.stem.split("-")[-1]))
        else:
            pages=[args.source]
        document=(analyze_geometry_document(pages,args.output,target_spacing=args.normalized_spacing)
                  if args.trace_staff_geometry else
                  analyze_document(pages,args.output,skip_staff_spaces=args.skip_staff_spaces))
    if args.trace_staff_geometry:
        result={"manifest_kind":"staff-geometry","schema_version":1,
                "source_sha256":hashlib.sha256(args.source.read_bytes()).hexdigest(),
                "source_coordinate_system":"input raster page, pixels, top left",
                "normalized_coordinate_system":"individual rectified staff raster, pixels, top left",
                "pdf_dpi":args.dpi if args.source.suffix.lower()==".pdf" else None,
                **document,
                "limitations":"Staff geometry candidates only; no grand-staff grouping or symbolic transcription."}
    else:result={"schema_version":3,"source_sha256":hashlib.sha256(args.source.read_bytes()).hexdigest(),
            "coordinate_system":"input raster page, pixels, top left",
            "pdf_dpi":args.dpi if args.source.suffix.lower()==".pdf" else None,
            "skip_staff_spaces":args.skip_staff_spaces,**document,
            "limitations":"Geometric evidence candidates only; no symbolic transcription."}
    (args.output/"manifest.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(f"Extracted {len(document['staffs'])} staff regions")

if __name__=="__main__":
    main()
