
# ✨ Living ASCII Portrait

An interactive, animated ASCII portrait built using HTML, CSS, and JavaScript. It transforms a portrait into a living digital artwork using ASCII characters, cinematic animations, and interactive visual effects.

This version is built from a selfie of two people. The photo is cut out from its background, converted to ASCII, and brought to life with fluttering cloth, a stirring beard, four blinking eyes that follow your cursor, and a cinematic zoom onto both faces.

## 🌌 Features

- **ASCII Portrait Rendering** – Converts a portrait into an interactive ASCII character composition.
- **Cinematic Reveal** – Characters gradually appear to reveal the complete portrait.
- **Smooth Face Zoom** – A cinematic camera movement brings the face into focus.
- **Animated Hair, Beard & Cloth** – Hair, beard and the niqab/hood fabric sway in a gentle breeze, with stray characters drifting off the edges.
- **Eye Animation** – All four eyes blink and track the cursor; each person blinks and looks independently.
- **Mouse Interaction** – Cursor movement influences the portrait with displacement and ripple effects.
- **Breathing Effect** – Subtle motion gives the portrait a living appearance.
- **Glow and Shimmer** – Delicate visual effects add depth to the ASCII artwork.
- **Responsive Design** – Canvas adjusts to different screen sizes.

## 🛠️ Tech Stack

- HTML5
- CSS3
- JavaScript
- HTML Canvas API
- Python (optional, for generating ASCII portrait data)
- Pillow, NumPy and OpenCV (Python dependencies for portrait generation)

## 📁 Project Structure

```text
Living-ASCII-Portrait/
│
├── index.html
├── styles.css
├── portrait-data.js
├── wallpaper.js
├── build_portrait_data.py
├── tanvir.jpg
├── debug/            (preview images written by the build script)
└── README.md
```

### File Description

| File | Description |
|---|---|
| `index.html` | Main HTML structure and canvas element |
| `styles.css` | Full-screen layout and styling |
| `portrait-data.js` | Generated ASCII portrait data |
| `wallpaper.js` | Animation engine, rendering, and interactions |
| `build_portrait_data.py` | Python script that cuts out the people, samples the photo and writes `portrait-data.js` |
| `tanvir.jpg` | Source photo used by the build script |

## 🚀 Getting Started

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
```

### 2. Open the Project

- Open Visual Studio Code.
- Select **File → Open Folder**.
- Choose the downloaded project folder.

### 3. Install Live Server

If you haven't already:

- Open the Extensions section in VS Code.
- Search for **Live Server**.
- Install the extension.

### 4. Run the Project

- Open `index.html`.
- Right-click inside the editor.
- Select **Open with Live Server**.

Your project will automatically open in your default browser.

That's it! Your Living ASCII Portrait is ready to run. ✨

## ⚙️ Regenerating the ASCII Portrait (Optional)

The Python script turns `tanvir.jpg` into `portrait-data.js`. Install the dependencies:

```bash
python3 -m pip install Pillow numpy opencv-python
```

Then run it from the project folder (paths are relative, nothing to edit):

```bash
python3 build_portrait_data.py
```

It also writes `debug/ascii_preview.png` (the ASCII render), `debug/region_preview.png` (which cells are hair / face / eye / body) and `debug/cutout_mask.png` (the background cut-out).

**Using a different photo?** The polygons for the faces, beard, glasses and the four eyes (`MAN_FACE`, `MAN_BEARD`, `GLASSES`, `EYES` and the segmentation seeds) are specific to this photo and are expressed in a 768×1024 coordinate space. Check them against `debug/region_preview.png` and adjust as needed.

**Note:** Python is only required for regenerating portrait data. You don't need it to run the existing project through Live Server.

## 🎨 How It Works

1. A portrait is processed into a grid of ASCII characters.
2. The generated data stores character positions, brightness, and portrait-region information.
3. JavaScript renders the characters on an HTML Canvas.
4. Animation effects control the portrait reveal, camera movement, hair/beard/cloth motion, and eye interactions.
5. Mouse movement adds another layer of interactivity.

## 💡 Highlights

This project explores how code can transform a static image into an interactive digital experience.

Instead of simply displaying an image, it uses ASCII characters, animation, and real-time interactions to create something that feels alive.

**Built with code, creativity, and a little bit of imagination.**

## 📜 License

No license has been specified for this project yet.
