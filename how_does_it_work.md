# How does this work?
(This document goes only as far as the code I wrote for `main_sw.py` and no more; implementation details of libraries used & camera calibration is outside the scope.)

## Plane Definer
The plane definer has two ArUco markers placed in a specific way to define a plane, so that when placed on the screen surface, the plane defined by the plane definer has the same plane as the screen.  
This is done by using pose estimation on the two markers to get two lines that pass straight through the center of each marker perpendicularly, and using the line from 8 and intersection point of both lines to define a plane.

<img width="1400" height="1050" alt="image" src="https://github.com/user-attachments/assets/27131a98-3ad2-4634-80d7-f2f12a7cb64f" />

Because the process is not perfect (mostly from camera resolution issues), the two lines may not make meet exactly at a point. `lineIntersect3D` (from https://github.com/graemerae/pyLineIntersect/blob/master/lineIntersect3D.py) is used to mitigate this problem.

## How the aim is decided
At this point the screen plane is defined as described above. The aim point is a single point on this screen plane.  
The gamepad attachment is used to find the aim by getting the intersection of the line of sight and the screen plane.

<img width="1400" height="1050" alt="image" src="https://github.com/user-attachments/assets/2ffa16b4-d61d-4f5f-9e22-1be75f5bdb3a" />

The line of sight is the line your view goes through seen from the sight part of the gamepad attachment. Script-wise this line is calculated by adjusting the internal representation of the dot grid w/ X/Y Offset.

## Aim Calibration & Actual Play
This step exists to set the reference point & axis for where on the screen plane corresponds to where on the computer screen.
For this 3 points are used as follows:

<img width="1400" height="1050" alt="image" src="https://github.com/user-attachments/assets/1608b74e-d514-456c-9a09-8d59443946fc" />

The first point is (1/4, 1/4) point. (The fraction represents distance from leftmost/uppermost edge of the screen, where 1 is the furthest possible point (rightmost/bottommost point))  
The second point is (3/4, 1/4) point, which is used with the first point to make the x-axis.  
Y-axis is automatically defined as the perpendicular line to the x-axis which intersects it on the first point.  
The third point is (1/4, 3/4) point.  
Second & third points are also used for getting the conversion ratio: distance from x/y-axis to aim point is appropriately multiplied by said conversion ratio (unique for each axis) to get the aim point's corresponding point on the screen.

<img width="1400" height="1050" alt="image" src="https://github.com/user-attachments/assets/7ccb8f7f-3949-477b-af5b-22d128edb297" />
