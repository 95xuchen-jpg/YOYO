import unittest
from types import SimpleNamespace
import numpy as np
from duo_geometry import Viewport, resolve_viewport, normalize, supported_shape


class GeometryTests(unittest.TestCase):
    def test_resolution_matrix(self):
        for w,h in ((800,450),(960,540),(1024,576),(1280,720),(1366,768),
                    (1600,900),(1920,1080),(2560,1440),(3840,2160)):
            with self.subTest(size=(w,h)):
                im=np.zeros((h,w,3),np.uint8)
                v=resolve_viewport(im)
                self.assertEqual(v,Viewport(0,0,w,h))
                self.assertEqual(normalize(im,v).shape,(448,800,3))
                self.assertEqual(v.physical((400,224)),(round(w/2),round(h/2)))

    def test_independent_heterogeneous_clients(self):
        for a,b in (((1280,720),(800,450)),((2560,1440),(960,540)),
                    ((1024,576),(1920,1080))):
            with self.subTest(a=a,b=b):
                for w,h in (a,b):
                    v=Viewport(0,0,w,h)
                    r=SimpleNamespace(width=w,height=h,x=-900,y=42)
                    point=v.client_normalized((643,317),r)
                    self.assertEqual((round(point[0]*w/800),round(point[1]*h/448)),v.physical((643,317)))

    def test_dpi_values_do_not_double_scale_physical_pixels(self):
        for dpi in (96,120,144,168,192):
            with self.subTest(dpi=dpi):
                w,h=round(800*dpi/96),round(450*dpi/96)
                self.assertEqual(Viewport(0,0,w,h).physical((400,224)),(round(w/2),round(h/2)))

    def test_verified_letterbox_16_10_and_4_3(self):
        for w,h in ((1280,800),(800,600),(1024,768)):
            with self.subTest(size=(w,h)):
                vh=round(w*9/16); top=(h-vh)//2
                im=np.zeros((h,w,3),np.uint8)
                im[top:top+vh]=[50,130,220]
                v=resolve_viewport(im)
                self.assertEqual(v,Viewport(0,top,w,vh))
                self.assertEqual(v.physical((0,0)),(0,top))
                self.assertEqual(normalize(im,v)[0,0].tolist(),[50,130,220])

    def test_reject_non_letterboxed_or_black_frame(self):
        for im in (np.full((600,800,3),100,np.uint8),np.zeros((600,800,3),np.uint8)):
            with self.assertRaises(ValueError): resolve_viewport(im)

    def test_reject_asymmetric_or_uncertain_bars(self):
        im=np.zeros((600,800,3),np.uint8)
        im[60:510]=100
        with self.assertRaises(ValueError): resolve_viewport(im)

    def test_coordinate_bounds(self):
        v=Viewport(0,0,533,300)
        for pt in ((-1,0),(0,-1),(800,0),(0,448),(float('nan'),2)):
            with self.subTest(pt=pt),self.assertRaises(ValueError): v.physical(pt)
        self.assertEqual(v.physical((799.99,447.99)),(532,299))

    def test_unsupported_shapes(self):
        for w,h in ((0,0),(400,225),(1000,1000),(2560,1080)):
            self.assertFalse(supported_shape(w,h))

    def test_invalid_viewport_never_crops_silently(self):
        with self.assertRaises(ValueError):
            normalize(np.zeros((450,800,3),np.uint8),Viewport(0,25,800,450))
