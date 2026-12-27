"""Independent, procedurally generated geometric test cases."""
import unittest
from PIL import Image, ImageDraw
from smart_music_recognition.layout import analyze_page, section_candidates


def page(groups, *, spacing=14, system_gap=100, staff_gap=60,
         connector_fraction=1.0, left=60):
    # groups: desired numbers of staves per system. Fixtures contain no
    # musical notes, only original staff geometry with optional connectors.
    ys=[]
    y=75
    for count in groups:
        system=[]
        for _ in range(count):
            system.append(y)
            y+=4*spacing+staff_gap
        ys.append(system)
        y+=system_gap
    image=Image.new("L",(800,y+50),255)
    d=ImageDraw.Draw(image)
    for system in ys:
        for i,y0 in enumerate(system):
            for k in range(5):
                d.line((left,y0+k*spacing,760,y0+k*spacing),fill=0,width=2)
            # Fake, disconnected shape to the left: not part of staff span.
            d.line((left-18,y0,left-18,y0+4*spacing),fill=0,width=2)
            if i:
                yprev=system[i-1]+4*spacing
                length=round((y0-yprev)*connector_fraction)
                d.line((left,yprev,left,yprev+length),fill=0,width=2)
    return image


class LayoutTests(unittest.TestCase):
    def test_single_staff_part(self):
        p=analyze_page(page([1,1,1]))
        self.assertEqual(p.signature,1)
        self.assertEqual(p.systems,((1,),(2,),(3,)))
        self.assertEqual(p.staff_spans[0].left,60)

    def test_grand_staff(self):
        p=analyze_page(page([2,2,2],spacing=11,staff_gap=55))
        self.assertEqual(p.signature,2)
        self.assertEqual(p.systems,((1,2),(3,4),(5,6)))

    def test_multi_staff(self):
        p=analyze_page(page([6,6],spacing=10,staff_gap=40,system_gap=85))
        self.assertEqual(p.role,"multi-staff")
        self.assertEqual(p.signature,6)
        self.assertEqual(len(p.systems),2)

    def test_incomplete_connector(self):
        p=analyze_page(page([2],connector_fraction=.5))
        self.assertEqual(p.role,"ambiguous")
        self.assertIsNone(p.signature)
        self.assertEqual(p.boundaries[0].decision,"uncertain")

    def test_mixed_system_size(self):
        p=analyze_page(page([2,1]))
        self.assertEqual(p.role,"ambiguous")

    def test_document_sections(self):
        specs=[[2,2],[2],[1,1],[1],[6],[6,6],[1]]
        layouts=[analyze_page(page(s),i+1) for i,s in enumerate(specs)]
        sections=section_candidates(layouts)
        self.assertEqual([(s["first_page"],s["last_page"],s["signature"]) for s in sections],
                         [(1,2,2),(3,4,1),(5,6,6),(7,7,1)])

    def test_unresolved_page_interrupts_section(self):
        a=analyze_page(page([1]),1)
        b=analyze_page(Image.new("L",(800,400),255),2)
        c=analyze_page(page([1]),3)
        sections=section_candidates([a,b,c])
        self.assertEqual(len(sections),3)
        self.assertEqual(sections[1]["status"],"unresolved")

if __name__=="__main__":
    unittest.main()
