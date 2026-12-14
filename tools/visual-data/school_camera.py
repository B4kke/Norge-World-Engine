"""Fit the Smedstuvegen view from hand picked architectural correspondences.

Reference: Tommy Gildseth, Nannestad videregående skole.JPG (Commons,
640 x 427). Points in Blender metres and raster pixels from top left.
The width/height of the main bay and the rear wing offsets constrain pose.
Do not update measured world coordinates with results of this fit.
"""
from math import atan, degrees, hypot
import numpy as np
from scipy.optimize import least_squares

anchors = np.array([
    [-3.97,0,11.85,293,77], [3.97,0,11.85,390,97],
    [-3.97,0,0,293,240], [3.97,0,0,391,236],
    [-3.70,-.92,11.25,296,85], [.2,-.92,11.25,345,94],
    [-3.70,-.92,3.61,296,191], [.2,-.92,3.61,345,193],
    [-29.4,33.2,8.1,97,177], [-29.4,33.2,0,97,228],
    [-23.4,36.3,11.85,145,157],
    [34.3,13.4,8.1,515,181], [34.3,13.4,0,515,225],
])
def basis(theta,pitch):
    c,s=np.cos(theta),np.sin(theta)
    h,v=np.cos(pitch),np.sin(pitch)
    return np.array([[c,-s,0],[s*v,c*v,-h],[s*h,c*h,v]])

def project(points,params):
    x,y,z,theta,pitch,focal=params
    camera=(points-[x,y,z])@basis(theta,pitch).T
    return [320,213.5]+focal*camera[:,:2]/camera[:,2:3]

def fit():
    def residual(params):
        return (project(anchors[:,:3],params)-anchors[:,3:]).ravel()
    result=least_squares(residual,[-8,-22,1.8,.25,.04,285],
        bounds=([-30,-55,.8,-.3,-.2,180],[1,-9,4,.8,.31,690]),loss='soft_l1',f_scale=3)
    return result.x

if __name__=='__main__':
    params=fit()
    print('pose',params)
    xy=project(anchors[:,:3],params)
    print('pixel errors',np.round(xy-anchors[:,3:],1))
    x,y,z,theta,pitch,focal=params
    c,s=5.96/hypot(5.96,5.26),5.26/hypot(5.96,5.26)
    def world(x,y):return [400.76-c*x+s*y,-166.23+s*x+c*y]
    print('eye',world(x,y),'target',world(x+20*np.sin(theta),y+20*np.cos(theta)),
          'pitch',pitch,'vertical fov',degrees(2*atan(213.5/focal)))
    for px,py in [(190,240),(388,255),(250,235),(158,250),(410,262),(497,243),(143,256),(340,279),(560,295),(80,335),(193,309),(424,295),(512,233),(104,231),(613,225)]:
        ray=basis(theta,pitch).T@np.array([px-320,py-213.5,focal])
        at=params[:3]-z/ray[2]*ray
        print(px,py,'u,v',np.round(-at[:2],2))
