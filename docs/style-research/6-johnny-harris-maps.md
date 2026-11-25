# Johnny Harris's own map workflow

Source: https://www.youtube.com/watch?v=GsojLuJpe_0  
Watched by: gemini-3.5-flash-lite (Gemini, by URL, no download), range 0:00-8:00, on 2026-11-25.  
This is Gemini's description, used only as style research.

Here is the requested extraction of map-making techniques from the video segment, followed by additional production notes.

---

### **Extracted Map-Making Techniques (Workflow 1)**

1. **Importing High-Resolution Vector Assets into After Effects**
   * **Technique:** Bring a layered Adobe Illustrator (`.ai`) file containing global/country map vector outlines directly into Adobe After Effects.
   * **How-To:** Drag/import the Illustrator file (`Jenkins With some countries.ai`) into the project panel. In the prompt dialogue, select **Footage** (rather than *Composition*), click OK, and place the footage into a new composition (recommended dimensions: 1920x1080, duration: ~3 minutes).
   * **Why:** Keeps the map entirely vector-based so it retains full fidelity during extreme digital zooms and reframing without pixelation.
   * **Timestamp:** 06:10 – 06:58

2. **Continuous Rasterization for Vector Zooming**
   * **Technique:** Enable continuous rasterization on the imported Illustrator layer inside After Effects.
   * **How-To:** Click the **Continuously Rasterize** icon (the small sun/star-like toggle with a pen line) on the vector layer in the timeline.
   * **Why:** Forces After Effects to recalculate vector curves dynamically at any scale, preventing blurriness when zooming deep into specific countries or regions.
   * **Timestamp:** 07:01 – 07:03

3. **Adding a Background Water/Base Layer**
   * **Technique:** Create a solid-color backdrop layer beneath the vector map to represent oceans/seas.
   * **How-To:** Press `Ctrl + Y` to open Solid Settings, pick a cyan/blue color (e.g., pale cyan solid), click OK, and place the solid layer directly beneath the map vector layer in the layer stack.
   * **Why:** Provides foundational contrast and color styling for landmasses vs. surrounding water.
   * **Timestamp:** 07:04 – 07:16

4. **Batch Color Grading Using Hue/Saturation Effects**
   * **Technique:** Rapidly alter the overall color of all landmasses without manual layer-by-layer recoloring.
   * **How-To:** Open the **Effects & Presets** panel, search for and apply **Hue/Saturation** to the vector map layer. Adjust the *Master Hue*, *Master Saturation*, and *Master Lightness* sliders in the effect controls.
   * **Why:** Allows fast, non-destructive global color adjustment of complex multi-country vector files.
   * **Timestamp:** 07:25 – 07:35

5. **Editing and Updating Global Stroke/Border Styles in Illustrator**
   * **Technique:** Modify border strokes (thickness and color) globally via Illustrator and have After Effects update automatically.
   * **How-To:** Open the master `.ai` file in Adobe Illustrator. Press `Ctrl + A` to select all layers/paths. Open the Stroke/Color panel, change the stroke color (e.g., to white), and save (`Ctrl + S`). Switch back to After Effects to see the auto-updated file.
   * **Why:** Enables batch styling of hundreds of international borders instantly rather than individually tweaking paths inside After Effects.
   * **Timestamp:** 05:35 – 05:59 and 07:36 – 07:58

---

### **Rules of Thumb Stated**
* **Start Somewhere:** Perfect mastery isn't required immediately; map-making skills evolve through years of practice and iterative refinement.
* **Match Hardware & Software Efficiency:** Use a robust workflow suited to your hardware/software pairing (leveraging optimized processor power for heavy After Effects compositions).

### **Tools, Plugins, and Asset Sources Named**
* **Software:** Adobe After Effects, Adobe Illustrator, Google Chrome / Mapbox Studio (referenced in timeline screenshots).
* **Hardware:** Lenovo Yoga 9i (Powered by 11th Gen Intel® Core™ Processor with Intel Iris® Xᵉ Graphics).
* **Plugins / Workflows Mentioned:** *Workflow 1* (Free using After Effects + Illustrator) vs. *Workflow 2* (Utilizing the $279 plugin **GeoLayers** + After Effects).
* **Asset Sources:** Custom Illustrator `.ai` files (e.g., "Jenkins With some countries.ai", offered as a Patreon subscriber perk).

### **Things to Avoid**
* Relying on low-resolution raster images for maps where close-up zooming is required (causes pixelation).
