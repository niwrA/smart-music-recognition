import unittest
from dataclasses import replace
from test_glyph_relations import gm,staff
from smart_music_recognition.vector_notes import place_vector_heads
from smart_music_recognition.native_arcs import read_native_arcs
from smart_music_recognition.native_arc_continuations import *
from smart_music_recognition.vector_shapes import PaintedPath
from smart_music_recognition.native_measure_scopes import MeasureScope


class ArcContinuationTests(unittest.TestCase):
    def fixture(self,page,incoming,*,part='P',other=False):
        x1,x2=(20,45) if incoming else (76,95)
        y=32
        a=(x1,y);b=(x2,y)
        d=x2-x1
        path=PaintedPath(page,1,(('m',(a,)),
             ('c',((x1+.2*d,y-9),(x2-.2*d,y-9),b)),
             ('l',((x2,y-1),)),('c',((x2-.2*d,y-12),(x1+.2*d,y-12),(x1,y-1))),
             ('l',(a,)),('h',())),'nonzero')
        cx=x2 if incoming else x1
        h=place_vector_heads([gm(1,'notehead.filled',(cx-6,36,cx+6,44),page=page)],(),(staff(),),page=page)[0]
        heads=[replace(h,positions=(replace(h.position,measure=0),))]
        if other:
            x=cx-13 if incoming else cx+13
            g=place_vector_heads([gm(2,'notehead.filled',(x-6,46,x+6,54),page=page)],(),(staff(),),page=page)[0]
            heads.append(replace(g,positions=(replace(g.position,measure=0),)))
        scopes=(MeasureScope(page,0,part,(0,),0,(0,0,100,100),(),()),)
        sf=(staff(),);doc=h.match.occurrence.key.document
        reads=read_native_arcs((path,),heads,scopes,sf,document=doc,page=page)
        return reads,heads,scopes,sf,doc

    def fragments(self,page,incoming,*,part='P',other=False,body=15):
        a,h,s,sf,doc=self.fixture(page,incoming,part=part,other=other)
        return propose_arc_fragments(a,h,s,sf,document=doc,page=page,
                      body_starts={} if body is None else {(0,0):body})

    def test_only_unique_adjacent_counterpart_authorizes_visual_pair(self):
        a=self.fragments(2,False);b=self.fragments(3,True)
        self.assertEqual(len(a),1);self.assertEqual(len(b),1)
        self.assertEqual(a[0].direction,'outgoing');self.assertEqual(b[0].direction,'incoming')
        r=resolve_arc_continuations(a+b,systems=((2,0),(3,0)))
        self.assertEqual(r.pairs,((a[0],b[0]),));self.assertEqual(r.unresolved,())
        self.assertEqual(r.pairs[0][0].span.role,'unresolved-arc-continuation')
        self.assertEqual(resolve_arc_continuations(a,systems=((2,0),(3,0))).unresolved,a)
        bad=replace(b[0],span=replace(b[0].span,page=4))
        self.assertFalse(resolve_arc_continuations(a+(bad,),systems=((2,0),(4,0))).pairs)

    def test_boundary_and_ambiguity_fences(self):
        self.assertFalse(self.fragments(3,True,other=True))
        self.assertFalse(self.fragments(2,False,other=True))
        self.assertFalse(self.fragments(3,True,body=None))
        self.assertFalse(self.fragments(3,True,body=25))
        a=self.fragments(2,False);b=self.fragments(3,True)
        for bad in (replace(b[0],side=-b[0].side),replace(b[0],staff_index=1),
                    replace(b[0],span=replace(b[0].span,part_id='Q'))):
            self.assertFalse(resolve_arc_continuations(a+(bad,),systems=((2,0),(3,0))).pairs)
        extra=replace(b[0],span=replace(b[0].span,members=('paint:2',)))
        self.assertFalse(resolve_arc_continuations(a+b+(extra,),systems=((2,0),(3,0))).pairs)

    def test_pair_requires_two_exact_replayed_operations(self):
        from types import SimpleNamespace
        a=self.fragments(2,False);b=self.fragments(3,True)
        r=resolve_arc_continuations(a+b,systems=((2,0),(3,0)))
        self.assertFalse(resolve_arc_continuations(a+(replace(b[0],free_height=b[0].free_height+.8),),
                         systems=((2,0),(3,0))).pairs)
        scopes=(self.fixture(2,False)[2][0],self.fixture(3,True)[2][0])
        def result(s,f):
            return SimpleNamespace(page=s.page,scale=3,region=s.region,document=f.span.document,
                   inventory=(SimpleNamespace(id='op:1',members=f.span.members),),accounted=('op:1',))
        results=tuple((s.id,result(s,f)) for s,f in zip(scopes,(a[0],b[0])))
        self.assertEqual(confirm_arc_continuations(r,scopes,results).pairs,r.pairs)
        self.assertFalse(confirm_arc_continuations(r,scopes,results[:1]).pairs)
        bad=results[1][1];bad.inventory=(SimpleNamespace(id='op:1',members=('paint:1','paint:2')),)
        self.assertFalse(confirm_arc_continuations(r,scopes,results).pairs)
