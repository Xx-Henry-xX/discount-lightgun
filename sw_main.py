import tkinter as tk
from tkinter import ttk
from tkinter.messagebox import *
from PIL import Image, ImageTk
import cv2
import numpy as np
import Geometry3D as g3d
import pyautogui
from pygamepad.gamepads import Gamepad
from threading import Thread, Event
import inputs
import os
import yaml

LOOP_PERIOD = 10

loop_thread = None
stopper_event = Event()

pyautogui.FAILSAFE = False # upper left is an actually possible location so

current_cam_id = -1
cap = None

aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
parameters = cv2.aruco.DetectorParameters()
detector = cv2.aruco.ArucoDetector(aruco_dict, parameters)

marker_size = 0.0375 # in m
marker_obj = np.zeros((4,3))
marker_obj[0] = [-marker_size / 2, marker_size / 2, 0]
marker_obj[1] = [marker_size / 2, marker_size / 2, 0]
marker_obj[2] = [marker_size / 2, -marker_size / 2, 0]
marker_obj[3] = [-marker_size / 2, -marker_size / 2, 0]
criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)

dot_gap = 0.015 # in meters
objp = np.zeros((5*4,3), np.float32)

def setup_grid_points(xoff, yoff): # offsets in cm
    global objp
    objp = np.zeros((5*4,3), np.float32)
    objp[:,:2] = np.mgrid[0:5,0:4].T.reshape(-1,2)
    for point in objp:
        point[0] -= 2
        point[0] *= dot_gap
        point[0] -= xoff * 0.01
        point[1] -= 2
        point[1] *= -1 * dot_gap
        point[1] -= yoff * 0.01
setup_grid_points(0, 0)

blobParams = cv2.SimpleBlobDetector_Params()
blobDetector = cv2.SimpleBlobDetector_create(blobParams)

if not os.path.exists("calibration.yaml"):
    showerror(title='Error', message='calibration.yaml not found\n(Calibration script link in readme.md)')
    raise FileNotFoundError("calibration.yaml not found")
with open("calibration.yaml", "r") as f:
    data = yaml.safe_load(f)
camera_matrix = np.array(data["camera_matrix"]["data"], dtype=np.float64).reshape(3, 3)
dist_coeffs = np.array(data["distortion_coefficients"]["data"], dtype=np.float64).reshape(1, -1)

screen_plane_points = []
screen_plane = []
base_points = []
aim_points = []
point_a = []
point_b = []
point_c = []

screen_xaxis = []
screen_yaxis = []

screen_width, screen_height = pyautogui.size()
ratio_x = []
ratio_y = []

gamepad = Gamepad()

def lineIntersect3D(PA,PB):
	# Find intersection point of lines in 3D space, in the least squares sense.
	# PA :          Nx3-matrix containing starting point of N lines
	# PB :          Nx3-matrix containing end point of N lines
	# P_Intersect : Best intersection point of the N lines, in least squares sense.
	# distances   : Distances from intersection point to the input lines
	# Graeme Rae 2017
	# Translated to python from Matlab Script originally written by:
	# Anders Eikenes, 2012
	# https://github.com/graemerae/pyLineIntersect/blob/master/lineIntersect3D.py

	Si = PB - PA #N lines described as vectors
	t1=np.sqrt(np.sum(Si*Si,axis=1))
	ni = Si /  np.transpose(t1*np.ones((3,1)))
	nx = ni[:,0]; ny = ni[:,1]; nz = ni[:,2]
	SXX = np.sum(nx*nx-1)
	SYY = np.sum(ny*ny-1)
	SZZ = np.sum(nz*nz-1)
	SXY = np.sum(nx*ny);
	SXZ = np.sum(nx*nz);
	SYZ = np.sum(ny*nz);
	S = [[SXX,SXY,SXZ],[SXY,SYY,SYZ],[SXZ,SYZ,SZZ]]
	S=np.array(S)
	CX  = np.sum(PA[:,0]*(nx*nx-1) +  PA[:,1]*(nx*ny)  +  PA[:,2]*(nx*nz))
	CY  = np.sum(PA[:,0]*(nx*ny)   +  PA[:,1]*(ny*ny-1) + PA[:,2]*(ny*nz))
	CZ  = np.sum(PA[:,0]*(nx*nz)   +  PA[:,1]*(ny*nz)  +  PA[:,2]*(nz*nz-1))
	C   = [CX,CY,CZ]
	C= np.array(C)
	P_intersect = np.linalg.lstsq(S,C); 
	N=len(PA)
	distances=np.zeros((N,1));
	for i in range(0,N): 
		Pdiff= P_intersect[0]-PA[i,:]
		ui=np.dot(Pdiff,Si[i,:].T)/ np.dot(Si[i,:],Si[i,:].T) ;
		distances[i]=np.linalg.norm(P_intersect[0]-PA[i,:]-ui*Si[i,:]);
	return P_intersect[0],distances.T[0]

class MainMenuFrame(ttk.Frame):
    def __init__(self, container : DiscountWebcamBasedLightgun):
        super().__init__(container)
        self.owner = container

        self.webcamid = ttk.Spinbox(self, from_=0, textvariable=container.webcamid_var)
        self.webcamid.place(x=100, y=85, width=130, height=30)

        self.xoffbox = ttk.Entry(self, textvariable=container.xoff_var)
        self.xoffbox.place(x=100, y=210, width=130, height=30)
        self.yoffbox = ttk.Entry(self, textvariable=container.yoff_var)
        self.yoffbox.place(x=100, y=245, width=130, height=30)
        self.offset_save = ttk.Button(self, text="Save Offsets", command=container.offset_setup)
        self.offset_save.place(x=20, y=280, width=210, height=30)

        self.label10 = ttk.Label(self, text="X Offset", anchor="center")
        self.label10.place(x=30, y=210, width=70, height=30)
        self.label11 = ttk.Label(self, text="Y Offset", anchor="center")
        self.label11.place(x=30, y=245, width=70, height=30)

        self.test_camera_button = ttk.Button(self, text="Test Camera", command=self.on_test_camera_button)
        self.test_camera_button.place(x=20, y=120, width=210, height=30)

        self.plane_define = ttk.Button(self, text="Define Screen Plane", command=self.on_plane_define)
        self.plane_define.place(x=480, y=90, width=160, height=90)

        self.aim_calib = ttk.Button(self, text="Calibrate Aim", command=self.on_aim_calib)
        self.aim_calib.place(x=480, y=180, width=160, height=90)

        self.play_button = ttk.Button(self, text="Play", command=self.on_play_button)
        self.play_button.place(x=480, y=270, width=160, height=90)

        self.label1 = ttk.Label(self, text="Camera ID", anchor="center")
        self.label1.place(x=20, y=85, width=70, height=30)

        self.label2 = ttk.Label(self, text="1. Set the Camera ID here and test\nif it's the camera you're going to use\n(Usually if you have just one\nyou can leave it at 0)", anchor="center")
        self.label2.place(x=20, y=15, width=210, height=70)

        self.label9 = ttk.Label(self, text="2. Set your center-sight offset (in cm)\n(Up & Right = Positive)", anchor="center")
        self.label9.place(x=20, y=175, width=220, height=35)

        self.label3 = ttk.Label(self, text="3. Do each of the below menus\nfrom top to bottom if it's your first\ntime or follow instructions", anchor="center")
        self.label3.place(x=320, y=0, width=320, height=90)

        self.label4 = ttk.Label(self, text="Created by Geonhee Park", anchor="center")
        self.label4.place(x=10, y=330, width=170, height=20)

        self.label6 = ttk.Label(self, text="If the position of your\nscreen relative to the\ncamera has changed:", anchor="center")
        self.label6.place(x=320, y=90, width=160, height=90)

        self.label7 = ttk.Label(self, text="If you reattached the gun\nattachment to your\ngamepad or screen resolution\n has changed:", anchor="center")
        self.label7.place(x=320, y=180, width=160, height=90)

        self.label8 = ttk.Label(self, text="If none of the above applies\n(= you have no issues that\nrequire some redos of\nsome processes):", anchor="center")
        self.label8.place(x=320, y=270, width=160, height=90)

    def on_test_camera_button(self):
        if (self.owner.valid_cam_id_check()):
            self.owner.open_camera_test()

    def on_plane_define(self):
        if (self.owner.valid_cam_id_check()):
            self.owner.open_define_screen_plane()

    def on_aim_calib(self):
        if (self.owner.valid_cam_id_check()):
            self.owner.open_calibrate_aim()

    def on_play_button(self):
        if (self.owner.valid_cam_id_check()):
            self.owner.open_play()

class CameraTestFrame(ttk.Frame):
    def __init__(self, container : DiscountWebcamBasedLightgun):
        super().__init__(container)
        self.owner = container
        self.image_loop_id = ""
        
        # Kept on self, or Python garbage-collects it and the image goes blank.
        self.cam_image = ttk.Label(self)
        self.cam_image.imgtk = ImageTk.PhotoImage(Image.new("RGB", (480, 360), None))
        self.cam_image.configure(image = self.cam_image.imgtk)
        self.cam_image.place(x=0, y=0, width=480, height=360)

        self.return_to_menu = ttk.Button(self, text="Return to Main Menu\n(Alt+Q)", command=self.on_return_to_menu)
        self.return_to_menu.place(x=480, y=270, width=160, height=90)

        self.topper = ttk.Label(self, text="Selected Camera ID:", anchor="center")
        self.topper.place(x=480, y=20, width=160, height=20)

        self.cam_id = ttk.Label(self, text="X", anchor="center")
        self.cam_id.place(x=480, y=40, width=160, height=20)

    def image_process(self):
        global cap
        ret, frame = cap.read()
        if ret:
            # Camera frame to Image
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(cv2image).resize((480,360))
            # Convert Image to PhotoImage
            imgtk = ImageTk.PhotoImage(image=img)
            self.cam_image.imgtk = imgtk
            self.cam_image.configure(image=imgtk)
        self.image_loop_id = self.after(LOOP_PERIOD, self.image_process)

    def initialize(self):
        global current_cam_id
        self.owner.bind("<Alt-q>", self.on_return_to_menu)
        self.cam_id.configure(text=str(current_cam_id))
        self.image_process()

    def on_return_to_menu(self, dummy = None):
        self.owner.unbind("<Alt-q>")
        # handle stopping capture and stuffs
        try:
            self.after_cancel(self.image_loop_id)
        except:
            pass
        self.owner.return_to_main()

class DefineScreenPlaneFrame(ttk.Frame):
    def __init__(self, container : DiscountWebcamBasedLightgun):
        super().__init__(container)
        self.owner = container
        self.image_loop_id = ""
        self.all_charuco_corners = []
        self.all_charuco_ids = []

        # Kept on self, or Python garbage-collects it and the image goes blank.
        self.cam_image = ttk.Label(self)
        self.cam_image.imgtk = ImageTk.PhotoImage(Image.new("RGB", (480, 360), None))
        self.cam_image.configure(image = self.cam_image.imgtk)
        self.cam_image.place(x=0, y=0, width=480, height=360)

        self.return_to_menu = ttk.Button(self, text="Return to Main Menu\n(Alt+Q)", command=self.on_return_to_menu)
        self.return_to_menu.place(x=480, y=270, width=160, height=90)

        self.topper = ttk.Label(self, text="Place Plane Definer\non the screen,\nand adjust its position\nuntil both markers\nare visible on the camera\n\nThen press S to capture", anchor="center")
        self.topper.place(x=480, y=10, width=160, height=120)

    def process(self, dummy = None):
        global cap
        global detector
        global criteria
        global camera_matrix
        global dist_coeffs
        ret, frame = cap.read()
        if (ret):
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.undistort(gray, camera_matrix, dist_coeffs)
            
            corners, ids, _ = detector.detectMarkers(gray)
            output = frame.copy()

            if ids is not None:
                main_marker = None
                sub_marker = None
                for id, corner in zip(ids, corners):
                    if id == 11:
                        main_marker = cv2.cornerSubPix(gray, corner, (7,7), (-1,-1), criteria)
                    if id == 8:
                        sub_marker = cv2.cornerSubPix(gray, corner, (7,7), (-1,-1), criteria)
            
                if main_marker is not None and sub_marker is not None:
                    pnp_ret, rvecs1, tvecs1 = cv2.solvePnP(marker_obj, main_marker, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE_SQUARE)
                    pnp_ret, rvecs2, tvecs2 = cv2.solvePnP(marker_obj, sub_marker, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE_SQUARE)

                    rotmat1, _ = cv2.Rodrigues(rvecs1)
                    fwdvecs1 = tvecs1 + np.matmul(rotmat1, np.array([[0], [0], [-0.225]]))
                    tvecs1 = tvecs1.flatten()
                    fwdvecs1 = fwdvecs1.flatten()
                    point_a.append(tvecs1)
                    point_b.append(fwdvecs1)
                    normal = np.matmul(rotmat1, np.array([[0], [0], [-1]])).flatten()
                    rotmat2, _ = cv2.Rodrigues(rvecs2)
                    fwdvecs2 = tvecs2 + np.matmul(rotmat2, np.array([[0], [0], [-0.26]]))
                    tvecs2 = tvecs2.flatten()
                    fwdvecs2 = fwdvecs2.flatten()
                    point_a.append(tvecs2)
                    point_b.append(fwdvecs2)
                    screen_point, _ = lineIntersect3D(np.array(point_a), np.array(point_b))
                    #normal = np.array(point_b[0]) - np.array(point_a[0])
                    np.save('screen_plane_points.npy', np.array([screen_point, normal]))
                    showinfo(title='Done', message='Screen Plane has been defined')
                    self.on_return_to_menu()

    def image_process(self):
        global cap
        ret, frame = cap.read()
        if ret:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.undistort(gray, camera_matrix, dist_coeffs)
            
            corners, ids, _ = detector.detectMarkers(gray)
            output = frame.copy()
            corners2 = []
            if ids is not None:
                for id, corner in zip(ids, corners):
                    corners2.append(cv2.cornerSubPix(gray, corner, (7,7), (-1,-1), criteria))
                cv2.aruco.drawDetectedMarkers(output, corners2, ids)
            # Camera frame to Image
            cv2image = cv2.cvtColor(output, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(cv2image).resize((480,360))
    
            # Convert Image to PhotoImage
            imgtk = ImageTk.PhotoImage(image=img)
            self.cam_image.imgtk = imgtk
            self.cam_image.configure(image=imgtk)
        self.image_loop_id = self.after(LOOP_PERIOD, self.image_process)
    
    def initialize(self):
        self.owner.bind("<Alt-q>", self.on_return_to_menu)
        self.owner.bind("<KeyPress-s>", self.process)
        self.image_process()
    
    def on_return_to_menu(self, dummy = None):
        self.owner.unbind("<Alt-q>")
        self.owner.unbind("<KeyPress-s>")
        # handle stopping capture and stuffs
        try:
            self.after_cancel(self.image_loop_id)
        except:
            pass
        self.owner.return_to_main()

class CalibrateAimFrame(ttk.Frame):
    def __init__(self, container : DiscountWebcamBasedLightgun):
        super().__init__(container)
        self.owner = container
        self.image_loop_id = ""
        self.progress = 0
        self.base_points = []
        self.aim_points = []

        # Kept on self, or Python garbage-collects it and the image goes blank.
        self.cam_image = ttk.Label(self)
        self.cam_image.imgtk = ImageTk.PhotoImage(Image.new("RGB", (480, 360), None))
        self.cam_image.configure(image = self.cam_image.imgtk)
        self.cam_image.place(x=0, y=0, width=480, height=360)

        self.return_to_menu = ttk.Button(self, text="Return to Main Menu\n(Alt+Q)", command=self.on_return_to_menu)
        self.return_to_menu.place(x=480, y=270, width=160, height=90)

        self.topper = ttk.Label(self, text="Aim at where\nthe mouse pointer is\nthen press S", anchor="center")
        self.topper.place(x=480, y=10, width=160, height=60)

        self.topper2 = ttk.Label(self, text="Progress:", anchor="center")
        self.topper2.place(x=480, y=170, width=160, height=20)

        self.progress_label = ttk.Label(self, text="X/3", anchor="center")
        self.progress_label.place(x=480, y=190, width=160, height=20)

    def process(self, dummy = None):
        global objp
        global cap
        global blobDetector
        global camera_matrix
        global dist_coeffs
        global screen_plane
        ret, frame = cap.read()
        if ret:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.undistort(gray, camera_matrix, dist_coeffs)
            ret, corners = cv2.findCirclesGrid(gray, (5,4), flags = cv2.CALIB_CB_SYMMETRIC_GRID, blobDetector = blobDetector)
            if corners is not None:
                main_marker = None
                if len(corners) == 20:
                    main_marker = corners
                if main_marker is not None:
                    pnp_ret, rvecs, tvecs = cv2.solvePnP(objp, corners, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE)
                    if pnp_ret:
                        rotmat, _ = cv2.Rodrigues(rvecs)
                        fwdvecs = np.matmul(rotmat, np.array([[0], [0], [-1]]))
                        tvecs = tvecs.flatten()
                        fwdvecs = fwdvecs.flatten()
                        shotline = g3d.Line(g3d.Point(tvecs), g3d.Vector(fwdvecs))
        
                        intersection = g3d.intersection(screen_plane, shotline)
                        if type(intersection) is g3d.Point:
                            self.aim_points.append([intersection.x, intersection.y, intersection.z])
                            if self.progress == 0:
                                self.base_points.append([screen_width / 4, screen_height / 4])
                            if self.progress == 1:
                                self.base_points.append([screen_width * 3 / 4, screen_height / 4])
                            if self.progress == 2:
                                self.base_points.append([screen_width / 4, screen_height * 3 / 4])
                            self.progress += 1
        self.progress_label.configure(text=str(self.progress) + "/3")
        if self.progress < 3:
            return
        global base_points
        global aim_points
        base_points = self.base_points
        aim_points = self.aim_points
        np.save('screen_aim_points.npy', aim_points)
        np.save('screen_base_points.npy', base_points)
        showinfo(title='Done', message='Aim Calibrated')
        self.on_return_to_menu()

    def image_process(self):
        global objp
        global screen_width
        global screen_height
        if self.progress == 0:
            pyautogui.moveTo(screen_width / 4, screen_height / 4)
        if self.progress == 1:
            pyautogui.moveTo(screen_width * 3 / 4, screen_height / 4)
        if self.progress == 2:
            pyautogui.moveTo(screen_width / 4, screen_height * 3 / 4)
        global cap
        ret, frame = cap.read()
        if ret:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.undistort(gray, camera_matrix, dist_coeffs)

            ret, corners = cv2.findCirclesGrid(gray, (5,4), flags = cv2.CALIB_CB_SYMMETRIC_GRID, blobDetector = blobDetector)
            output = frame.copy()

            if corners is not None:
                main_marker = None
                if len(corners) == 20:
                    main_marker = corners
                if main_marker is not None:
                    pnp_ret, rvecs, tvecs = cv2.solvePnP(objp, corners, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE)
                    output = cv2.drawChessboardCorners(output, (5,4), corners, ret)
                    global dot_gap
                    cv2.drawFrameAxes(output, camera_matrix, dist_coeffs, rvecs, tvecs, dot_gap * 1.5)

            # Camera frame to Image
            cv2image = cv2.cvtColor(output, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(cv2image).resize((480,360))
    
            # Convert Image to PhotoImage
            imgtk = ImageTk.PhotoImage(image=img)
            self.cam_image.imgtk = imgtk
            self.cam_image.configure(image=imgtk)
        self.image_loop_id = self.after(LOOP_PERIOD, self.image_process)
    
    def initialize(self):
        self.owner.bind("<Alt-q>", self.on_return_to_menu)
        self.owner.bind("<KeyPress-s>", self.process)
        self.progress = 0
        self.progress_label.configure(text=str(self.progress) + "/3")
        self.image_process()
        self.focus()
    
    def on_return_to_menu(self, dummy = None):
        # handle stopping capture and stuffs
        self.owner.unbind("<Alt-q>")
        self.owner.unbind("<KeyPress-s>")
        try:
            self.after_cancel(self.image_loop_id)
        except:
            pass
        self.owner.return_to_main()

class PlayFrame(ttk.Frame):
    def __init__(self, container : DiscountWebcamBasedLightgun):
        super().__init__(container)
        self.owner = container
        self.image_loop_id = ""
        
        self.livecamupdate_var = tk.BooleanVar()
        self.showdetectedmarker_var = tk.BooleanVar()
        self.showposeestimation_var = tk.BooleanVar()

        # Kept on self, or Python garbage-collects it and the image goes blank.
        self.cam_image = ttk.Label(self)
        self.cam_image.imgtk = ImageTk.PhotoImage(Image.new("RGB", (480, 360), None))
        self.cam_image.configure(image = self.cam_image.imgtk)
        self.cam_image.place(x=0, y=0, width=480, height=360)

        self.return_to_menu = ttk.Button(self, text="Return to Main Menu\n(Alt+Q)", command=self.on_return_to_menu)
        self.return_to_menu.place(x=480, y=270, width=160, height=90)

        self.label1 = ttk.Label(self, text="Make sure to enable\nJoyToKey or anything\nyou're using to map\ngamepad buttons to\nmouse clicks", anchor="center")
        self.label1.place(x=480, y=10, width=160, height=80)

        self.checkbutton1 = ttk.Checkbutton(self, text="Live Camera Update", variable=self.livecamupdate_var)
        self.checkbutton1.place(x=480, y=130, width=160, height=30)

        self.checkbutton2 = ttk.Checkbutton(self, text="Show Detected Marker", variable=self.showdetectedmarker_var)
        self.checkbutton2.place(x=480, y=160, width=160, height=30)

        self.checkbutton3 = ttk.Checkbutton(self, text="Show Pose Estimation", variable=self.showposeestimation_var)
        self.checkbutton3.place(x=480, y=190, width=160, height=30)

        self.livecamupdate_var.set(True)
        self.showdetectedmarker_var.set(True)
        self.showposeestimation_var.set(True)

    def process(self, event : Event):
        global objp
        global cap
        while (not event.is_set()):
            ret, frame = cap.read()
            if ret:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray = cv2.undistort(gray, camera_matrix, dist_coeffs)
            
                ret, corners = cv2.findCirclesGrid(gray, (5,4), flags = cv2.CALIB_CB_SYMMETRIC_GRID, blobDetector = blobDetector)
                output = frame.copy()
            
                if corners is not None:
                    main_marker = None
                    if len(corners) == 20:
                        main_marker = corners
                    if main_marker is not None:
                        pnp_ret, rvecs, tvecs = cv2.solvePnP(objp, main_marker, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE)
            
                        output = cv2.drawChessboardCorners(output, (5, 4), corners, ret)
                        global dot_gap
                        cv2.drawFrameAxes(output, camera_matrix, dist_coeffs, rvecs, tvecs, dot_gap * 1.5)
            
                        rotmat, _ = cv2.Rodrigues(rvecs)
                        fwdvecs = tvecs + np.matmul(rotmat, np.array([[0], [0], [-1]]))
            
                        tvecs = tvecs.flatten()
                        fwdvecs = fwdvecs.flatten()
                        shotline = g3d.Line(g3d.Point(tvecs), g3d.Point(fwdvecs))
                        intersection = g3d.intersection(screen_plane, shotline)
                        
                        if type(intersection) is g3d.Point:
                            pos_vector = intersection.pv() - g3d.Vector(aim_points[0])
                            xproj = g3d.get_projection_length(pos_vector, screen_xaxis)
                            yproj = g3d.get_projection_length(pos_vector, screen_yaxis)
                            xpos = xproj * ratio_x + 1 * base_points[0][0]
                            ypos = yproj * ratio_y + 1 * base_points[0][1]# + 100
                            xpos = max(0, min(screen_width-1, xpos))
                            ypos = max(0, min(screen_height-1, ypos))
                            #mouse.move(xpos, ypos, absolute=True, duration=0)
                            pyautogui.moveTo(xpos, ypos)

    def image_process(self):
        if self.livecamupdate_var.get():
            global cap
            global objp
            ret, frame = cap.read()
            if ret:
                if self.showdetectedmarker_var.get() or self.showposeestimation_var.get():
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    gray = cv2.undistort(gray, camera_matrix, dist_coeffs)
                    ret, corners = cv2.findCirclesGrid(gray, (5,4), flags = cv2.CALIB_CB_SYMMETRIC_GRID, blobDetector = blobDetector)
                    if corners is not None:
                        main_marker = None
                        if len(corners) == 20:
                            main_marker = corners
                        if main_marker is not None:
                            if self.showdetectedmarker_var.get():
                                frame = cv2.drawChessboardCorners(frame, (5, 4), corners, ret)
                            if self.showposeestimation_var.get():
                                pnp_ret, rvecs, tvecs = cv2.solvePnP(objp, main_marker, camera_matrix, dist_coeffs, None, None, False, cv2.SOLVEPNP_IPPE)
                                global dot_gap
                                cv2.drawFrameAxes(frame, camera_matrix, dist_coeffs, rvecs, tvecs, dot_gap * 1.5)
                
                # Camera frame to Image
                cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(cv2image).resize((480,360))
        
                # Convert Image to PhotoImage
                imgtk = ImageTk.PhotoImage(image=img)
                self.cam_image.imgtk = imgtk
                self.cam_image.configure(image=imgtk)
        self.image_loop_id = self.after(LOOP_PERIOD, self.image_process)
    
    def initialize(self):
        self.owner.bind("<Alt-q>", self.on_return_to_menu)
        self.image_process()
        global stopper_event
        global loop_thread
        stopper_event.clear()
        loop_thread = Thread(target=self.process, kwargs={'event': stopper_event})
        loop_thread.start()
    
    def on_return_to_menu(self, dummy = None):
        self.owner.unbind("<Alt-q>")
        global stopper_event
        stopper_event.set()
        try:
            self.after_cancel(self.image_loop_id)
        except:
            pass
        self.owner.return_to_main()

class DiscountWebcamBasedLightgun(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Discount Webcam Based Lightgun")
        self.geometry("640x360")
        self.resizable(False, False)
        self.geometry(
            f"+{(self.winfo_screenwidth() - 640) * 3 // 4}"
            f"+{(self.winfo_screenheight() - 360) * 3 // 4}"
        )

        self.webcamid_var = tk.IntVar()
        self.xoff_var = tk.DoubleVar()
        self.yoff_var = tk.DoubleVar()

        self.mainmenuframe = MainMenuFrame(self)
        self.mainmenuframe.place(x=0, y=0, width=640, height=360)

        self.camtestframe = CameraTestFrame(self)
        self.camtestframe.place(x=0, y=0, width=640, height=360)

        self.planedefineframe = DefineScreenPlaneFrame(self)
        self.planedefineframe.place(x=0, y=0, width=640, height=360)

        self.aimcalibrateframe = CalibrateAimFrame(self)
        self.aimcalibrateframe.place(x=0, y=0, width=640, height=360)

        self.playframe = PlayFrame(self)
        self.playframe.place(x=0, y=0, width=640, height=360)

        self.return_to_main()
        self.file_check()
        try:
            sight_offset = np.load('sight_offset.npy')
            self.xoff_var.set(sight_offset[0])
            self.yoff_var.set(sight_offset[1])
        except (OSError):
            self.xoff_var.set(0)
            self.yoff_var.set(0)
        setup_grid_points(self.xoff_var.get(), self.yoff_var.get())

    def valid_cam_id_check(self):
        global current_cam_id
        global cap
        if (current_cam_id == self.webcamid_var.get()):
            return True
        cap = cv2.VideoCapture(self.webcamid_var.get())
        current_cam_id = self.webcamid_var.get()
        ret, frame = cap.read()
        if (not ret):
            showerror(title='Error', message='Camera ID ' + str(self.webcamid_var.get()) + ' not found or not working')
            cap.release()
            current_cam_id = -1
        return ret

    def file_check(self):
        global camera_matrix
        global dist_coeffs
        global screen_plane_points
        global screen_plane
        global base_points
        global aim_points

        global point_a
        global point_b
        global point_c

        global screen_xaxis
        global screen_yaxis

        global ratio_x
        global ratio_y

        try:
            screen_plane_points = np.load('screen_plane_points.npy')
            screen_plane = g3d.Plane(g3d.Point(screen_plane_points[0]), g3d.Vector(screen_plane_points[1]))
        except (OSError):
            self.mainmenuframe.plane_define.state(['!disabled'])
            self.mainmenuframe.aim_calib.state(['disabled'])
            self.mainmenuframe.play_button.state(['disabled'])
            return
        try:
            base_points = np.load('screen_base_points.npy') # screen pos shot when calibrating
            aim_points = np.load('screen_aim_points.npy') # above in 3d space, on screen plane
        except (OSError):
            self.mainmenuframe.plane_define.state(['!disabled'])
            self.mainmenuframe.aim_calib.state(['!disabled'])
            self.mainmenuframe.play_button.state(['disabled'])
            return

        point_a = g3d.Point(aim_points[0])
        point_b = g3d.Point(aim_points[1])
        point_c = g3d.Point(aim_points[2])

        screen_xaxis = g3d.Vector(point_a, point_b)
        screen_yaxis = g3d.Vector(screen_plane_points[1] * -1).cross(screen_xaxis) # orthogonal to both normal & xaxis vector

        ratio_x = (base_points[1][0] - base_points[0][0]) / g3d.distance(point_a, point_b)
        ratio_y = (base_points[2][1] - base_points[0][1]) / g3d.distance(point_a, point_c)

        self.mainmenuframe.plane_define.state(['!disabled'])
        self.mainmenuframe.aim_calib.state(['!disabled'])
        self.mainmenuframe.play_button.state(['!disabled'])
        return

    def offset_setup(self, dummy = None, dummy2 = None, dummy3 = None):
        try:
            setup_grid_points(self.xoff_var.get(), self.yoff_var.get())
            np.save('sight_offset.npy', np.array([self.xoff_var.get(), self.yoff_var.get()]))
        except (tk.TclError):
            showerror("Error", "That's not a number")
        else:
            showinfo("Saved", "Offsets Saved")

    def return_to_main(self):
        self.file_check()
        self.mainmenuframe.tkraise()

    def open_camera_test(self):
        if (self.valid_cam_id_check()):
            self.camtestframe.initialize()
            self.camtestframe.tkraise()
    
    def open_define_screen_plane(self):
        if (self.valid_cam_id_check()):
            self.planedefineframe.initialize()
            self.planedefineframe.tkraise()
    
    def open_calibrate_aim(self):
        if (self.valid_cam_id_check()):
            self.aimcalibrateframe.initialize()
            self.aimcalibrateframe.tkraise()
    
    def open_play(self):
        if (self.valid_cam_id_check()):
            self.playframe.initialize()
            self.playframe.tkraise()


if __name__ == "__main__":
    if len(inputs.devices.gamepads) <= 0:
        showerror(title='Error', message='Gamepad not found\n(Connect one and restart this software)')
    else:
        gamepad.listen()
        app = DiscountWebcamBasedLightgun()
        app.mainloop()

stopper_event.set()
try:
    cap.release()
except:
    pass