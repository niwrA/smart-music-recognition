"""Original, generated geometric fixtures: no third-party musical material."""
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw
from smart_music_recognition.vision import detect_staffs, barline_candidates, filled_head_candidates
from smart_music_recognition.cli import analyze_pages

def fixture():
    image=Image.new("L",(800,390),255)
    d=ImageDraw.Draw(image)
    for y0 in (100,280):
        for i in range(5):
            d.line((30,y0+i*16,770,y0+i*16),fill=0,width=2)
        for x in (350,770):
            d.line((x,y0,x,y0+64),fill=0,width=2)
    # Isolated filled glyphs at known staff positions, not a musical passage.
    for x,y in [(175,108),(475,132)]:
        d.ellipse((x-11,y-7,x+11,y+7),fill=0)
        d.line((x+10,y,x+10,y-38),fill=0,width=2)
    return image

class VisionTests(unittest.TestCase):
    def test_staffs(self):
        image=fixture()
        staffs=detect_staffs(image)
        self.assertEqual(len(staffs),2)
        self.assertAlmostEqual(staffs[0].spacing,16)
        self.assertEqual(staffs[0].left,30)
        self.assertLessEqual(abs(staffs[0].right-770),1)

    def test_barlines(self):
        image=fixture()
        b=barline_candidates(image,detect_staffs(image)[0])
        self.assertEqual(len(b["candidates_x"]),2)
        self.assertLessEqual(abs(b["candidates_x"][0]-350),1)
        self.assertLessEqual(abs(b["candidates_x"][1]-770),1)

    def test_noteheads(self):
        image=fixture()
        h=filled_head_candidates(image,detect_staffs(image)[0])
        self.assertEqual([x.staff_step_from_top for x in h],[1,4])
        self.assertTrue(all(abs(n.x-x)<=2 for n,x in zip(h,[175,475])))

    def test_no_staff(self):
        self.assertEqual(detect_staffs(Image.new("L",(800,400),255)),[])

    def test_extract(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"page.png"
            fixture().save(path)
            records=analyze_pages([path],Path(temp)/"output")
            self.assertEqual(len(records),2)
            self.assertTrue(all((Path(temp)/"output"/r["image"]).is_file() for r in records))

if __name__=="__main__":
    unittest.main()
