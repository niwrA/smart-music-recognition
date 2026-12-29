"""Original geometric distortion fixtures, without source music."""
import math
import unittest
import numpy as np
from PIL import Image,ImageDraw
from smart_music_recognition.staff_geometry import detect_staff_geometry,rectify_staff
from smart_music_recognition.vision import detect_staffs


def warped_fixture(seed=0,spacing=12,width=620,*,missing_line=False):
    height=260 if spacing>=10 else 170
    left,right=42,width-37
    rng=np.random.default_rng(seed)
    y,x=np.mgrid[:height,:width]
    # Smooth shadow + independent low-amplitude sensor noise.
    gray=np.clip(241-46*(1-x/width)**2-13*np.sin(y/height*np.pi)+rng.normal(0,1.3,(height,width)),0,255)
    image=Image.fromarray(gray.astype(np.uint8));d=ImageDraw.Draw(image)
    def oracle(staff,x):
        u=(x-left)/(right-left)
        if staff==0:
            return 25+9*math.sin(2*math.pi*u)+10*u,spacing*(.96+.12*u)
        return height*.58-7*math.sin(2*math.pi*u)-11*u,spacing*(1.07-.13*u)
    for staff in range(2):
        for k in range(4 if missing_line else 5):
            pts=[(x,oracle(staff,x)[0]+k*oracle(staff,x)[1]) for x in range(left,right+1)]
            d.line(pts,fill=46,width=max(1,round(spacing*.09)))
        # Handwritten-like diagonal strokes, bar-like connectors, and small
        # isolated ellipses deliberately compete with horizontal line rows.
        for x in (100,223,352,490):
            if x>right:continue
            y0,s=oracle(staff,x)
            d.line((x,y0,x,y0+(3 if missing_line else 4)*s),fill=45,width=1)
            cy=y0+2.5*s
            d.ellipse((x+4,cy-.35*s,x+4+1.15*s,cy+.35*s),fill=50)
    return image,oracle,left,right


class StaffGeometryTests(unittest.TestCase):
    def assert_geometry(self,image,oracle,left,right,tolerance):
        tracks=detect_staff_geometry(image)
        self.assertEqual(len(tracks),2)
        errors=[]
        for i,g in enumerate(tracks):
            self.assertLessEqual(abs(g.left-left),8)
            self.assertLessEqual(abs(g.right-right),8)
            for x in np.linspace(left+15,right-15,19):
                t,s=oracle(i,x)
                for k in range(5):errors.append(abs(g.source_y(float(x),2*k)-(t+k*s)))
            self.assertGreater(len(g.observations),8)
            self.assertTrue(all(len(o.support)==5 for o in g.observations))
        self.assertLessEqual(max(errors),tolerance)
        return tracks

    def test_curved_staves_and_variable_spacing(self):
        image,oracle,left,right=warped_fixture(2)
        self.assert_geometry(image,oracle,left,right,2.1)

    def test_small_raster_staves(self):
        image,oracle,left,right=warped_fixture(3,spacing=4.4)
        self.assert_geometry(image,oracle,left,right,1.55)

    def test_reversible_staff_coordinates_and_flattening(self):
        im,oracle,l,r=warped_fixture(4)
        g=detect_staff_geometry(im)[0]
        normalized=rectify_staff(im,g,target_spacing=16,margin_spaces=3)
        m=normalized.mapping
        for x in np.linspace(g.left+1,g.right-1,12):
            for step in (-4,0,3,8,11):
                y=g.source_y(float(x),step)
                u,v=m.from_source(float(x),y)
                self.assertAlmostEqual(v,(3+step/2)*16,places=7)
                ox,oy=m.to_source(u,v)
                self.assertAlmostEqual(ox,x,places=7)
                self.assertAlmostEqual(oy,y,places=7)
        # Compare actual raster line darkness after resampling. Coordinates
        # are not sufficient to claim successful normalization.
        pixels=np.asarray(normalized.image)
        for y in normalized.staff.lines_y:
            row=pixels[round(y)-1:round(y)+2,15:-15].min(0)
            self.assertGreater((row<185).mean(),.85)
        with self.assertRaises(ValueError):g.at(g.left-1)

    def test_four_lines_are_not_seeded(self):
        image,_,_,_=warped_fixture(2,missing_line=True)
        self.assertEqual(detect_staff_geometry(image),())

    def test_blank_shadows_and_vertical_grid_do_not_seed(self):
        im=Image.new("L",(620,300),230);d=ImageDraw.Draw(im)
        for x in range(30,600,35):d.line((x,30,x,270),fill=50,width=2)
        d.rectangle((0,0,20,299),fill=110)
        self.assertEqual(detect_staff_geometry(im),())

    def test_clean_staff_compatibility(self):
        from test_vision import fixture
        im=fixture()
        self.assertEqual(len(detect_staffs(im)),2)
        g=detect_staff_geometry(im)
        self.assertEqual(len(g),2)
        self.assertAlmostEqual(g[0].spacing,16,delta=.4)
        self.assertAlmostEqual(g[0].source_y(400,0),100,delta=1)

    def test_geometry_manifest_has_separate_coordinates(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from smart_music_recognition.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            im,_,_,_=warped_fixture(8,spacing=4.4)
            path=Path(tmp)/"source.png";im.save(path)
            output=Path(tmp)/"out"
            with patch("sys.argv",["smr",str(path),str(output),"--trace-staff-geometry",
                                   "--normalized-spacing","16"]):
                main()
            manifest=json.loads((output/"manifest.json").read_text())
            self.assertEqual(manifest["manifest_kind"],"staff-geometry")
            self.assertEqual(manifest["schema_version"],1)
            self.assertEqual(len(manifest["staffs"]),2)
            for record in manifest["staffs"]:
                self.assertEqual(record["normalized_staff"]["spacing"],16)
                self.assertTrue((output/record["image"]).is_file())
                self.assertTrue(record["source_geometry"]["observations"])
                self.assertNotIn("filled_heads",record)
