# Experimental Discount Webcam-based PC Lightgun
(You also need a gamepad and some paper cutouts)

As this is part of a university graduation project, please do leave some feedback in Issues or drop me a DM in Discord (`xx_henry_xx`)

Also to keep this project AI-Free (as much as I can) all AI-written Issues/Pull Requests/Anything will be ignored

## Steps

### 1. Craft the hardwares
You need:
- a printer
- at least 4 sheets of printer paper
  - Optional: 2 of the above sheet can be label paper
- flat sturdy sliceable material (like cardboard box)
- flat light sliceable material (like cereal box)

Files to print are in `gconHW.pdf`  
All the instructions are in `assembly_instructions.pdf`

### 2. Camera Calibration

Camera calibration (to improve accuracy on camera image edges) requires third party scripts:
Go to https://github.com/Vihaan30g/webcam-calibration-opencv/ and follow the Quick Start guide up to 4. Calibrate

**IMPORTANT NOTE**: Due to some possible vibe coding shenanigans, 5.0 and newer versions of `opencv-contrib-python` does not work: use the 4.x versions instead. (The `requirements.txt` in this repo has `opencv-contrib-python>=4.7.0, <5.0` and other requirements for the lightgun system, so you can use that instead for `pip install -r requirements.txt`.)

Once you're ran `python3 scripts/calibrate.py [--visualize]` there should be `data/calibration_results/calibration.yaml` file in the calibration repo's directory; copy and paste to the same directory as this repo's `sw_main.py`.

### 3. Run the software
First connect a gamepad, then run `python3 sw_main.py`
(You can reuse the venv from Camera Calibration if you used this repo's `requirements.txt`)

All you have to do is following the given instructions, but here are some details that might help:
1. Upper left of the main menu decides which Camera ID to use for your lightgun. Test Camera button will show you the live  capture so that you can see if you set the right ID.
   - Note that if you press the Test Camera button or any of the buttons in step 3 after initial startup or changing the camera id, there will be a long pause to get the camera working.
2. Lower left of the main menu sets the offset of the line of sight from the center of the dot panel; write the horizontal / vertical distance from the center of the panel in centimeters to X / Y Offset. The center is also marked on the edge of the panel, so you can use those and a ruler to measure the distances. <img width="983" height="764" alt="offset_explanation" src="https://github.com/user-attachments/assets/c5622ecd-13f9-48e0-9386-15f9712dd4e8" />
   - If you don't have a ruler with centimeter units...Tough luck. You'll need some unit converter.
3. The right half of the main menu contains three buttons; go through each of those in order. Note that the lower buttons will be disabled if you didn't go through the upper buttons (and generated their respective files).
   1. (Define Screen Plane) Get the screen definer and hold it in a way that the standees without the markers (labeled "Left" & "Right") are flush with the screen you're using AND both markers (those square things on "8" & "11" standees) are visible on the camera. Keep holding it that way and press S on your keyboard.
   2. (Calibrate Aim) Aim your gamepad lightgun at where the mouse cursor is currently is at, and press S on your keyboard. If needed use JoyToKey to map gamepad buttons to keyboard S. After 3 shots the aim should be calibrated.
   3. (Play) See the next section

### 4. PLAY!
Get a way to map gamepad buttons to mouse buttons like JoyToKey (https://joytokey.net/), map either RB or RT (or LB or LT if you are left-handed and taped the attachment on the left side) to left click, and map additional buttons as needed for your game (like A to right click)  
Then hit Play on the software's main menu.

### 5. For Returning Users
The following list gives what changes require what steps to be redone. (Except for the camera calibration, these are also shown on the software's main menu.)
- If you changed the camera itself or its capturing mode (Resolution or FPS)
  - Redo everything from the camera calibration
- If the camera's relative position to the screen has changed (including changing to a different screen)
  - Redo Define Screen Plane & Aim Calibration (in that order)
- If the gamepad attachment fell off and you had to tape it again
  - Redo Aim Calibration
- If none of the above applies
  - Just Hit Play (Don't forget JoyToKey or whatever you use to map shoulder/trigger button to mouse)

## Known Issues & Limitations
- The aim can be very shaky
- Cursor movement can be very choppy
- This does not emulate mouse hardware; only acts like a macro to move your cursor (so compatibility is limited to some PC native games)
- Only tested on Windows

<sup><sub>C++ would have let me use mouse emulation & make things potentially faster but it's C++</sub></sup>

## Compatible Games (I personally tested)
- Metro Cop (https://badcomputer0.itch.io/metro-cop)
- Biocrisis Return 2 the Lab Demo (https://store.steampowered.com/app/1835570/BioCrisis_Return_2_the_Lab/)
