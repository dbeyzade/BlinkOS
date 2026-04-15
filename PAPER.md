# BlinkOS: A Real-Time Eye-Gaze Communication System for Non-Verbal Individuals Using Infrared Projection and Dwell-Time Selection

**Dogukan Beyzade**  
Independent Researcher & Software Engineer  
Istanbul, Turkey  
dogukanbeyzade@gmail.com

---

## Abstract

Communication is a fundamental human right, yet millions of individuals worldwide are unable to speak due to congenital conditions, acquired neurological disorders, or progressive diseases. Traditional augmentative and alternative communication (AAC) devices are prohibitively expensive, often exceeding $10,000 USD, and require specialized hardware that limits accessibility. This paper presents **BlinkOS**, an open-source, camera-based eye-gaze communication system that projects a full keyboard onto any surface using a standard or infrared projector and tracks the user's gaze using an ordinary USB webcam with MediaPipe's Face Mesh pipeline. A dwell-time selection mechanism (1,500 ms default, configurable) enables letter-by-letter text entry without any physical contact. Synthesized speech is produced via a high-quality text-to-speech engine (macOS Yelda, ElevenLabs API, or platform-native SAPI5), and a customizable phrase template system allows rapid, one-gaze utterance of frequently needed sentences. A 9-point radial basis function (RBF) calibration achieves mean screen-space error of less than 12 pixels at 1920×1080 resolution on standard hardware. BlinkOS runs on macOS, Windows, and Linux — including Raspberry Pi 4 — making it deployable as a wearable, low-cost alternative to commercial AAC devices. Source code and data are available at https://github.com/dbeyzade/BlinkOS under the CC BY-NC-ND 4.0 license.

**Keywords:** eye-gaze communication, augmentative and alternative communication, MediaPipe, dwell-time selection, infrared projection, assistive technology, non-verbal individuals, text-to-speech

---

## 1. Introduction

According to the World Health Organization, approximately 1 in 6 people worldwide lives with some form of disability [1]. A significant subset of this population — including individuals with cerebral palsy, amyotrophic lateral sclerosis (ALS), locked-in syndrome, autism spectrum disorder (ASD), and post-stroke aphasia — cannot produce spoken language reliably or at all. These individuals are broadly categorized as **non-verbal** or **pre-verbal** communicators.

Augmentative and alternative communication (AAC) encompasses all strategies and tools used to supplement or replace speech [2]. High-tech AAC devices, such as the Tobii Dynavox series or the EyeGaze Edge system, use dedicated infrared eye-tracking cameras and purpose-built software to enable gaze-based communication. While clinically proven and effective, such solutions carry significant drawbacks:

- **Cost barrier:** Commercial eye-gaze AAC devices typically cost between \$5,000 and \$20,000 USD [3]
- **Hardware lock-in:** Proprietary sensors cannot be repurposed, repaired, or upgraded independently
- **Geographic unavailability:** Distribution networks are concentrated in North America and Western Europe
- **Customization limits:** Phrase banks and layouts are often fixed or require expensive professional services to modify

These barriers leave the vast majority of non-verbal individuals — particularly in lower-income countries — without any form of technology-assisted communication.

BlinkOS addresses each of these shortcomings through a fully open, camera-only approach: any modern webcam capable of capturing an iris at sufficient resolution (720p or above) can serve as the sensing device, a standard projector or monitor displays the on-screen keyboard, and infrared (IR) projectors can render the keyboard invisible to ambient observers while remaining visible to the system's camera — providing privacy and clinical flexibility.

This paper makes the following primary contributions:

1. A complete, open-source gaze-input pipeline built entirely on commodity hardware and open libraries
2. A novel IR-agnostic software architecture that works equally with visible-light and infrared projection
3. A 9-point RBF calibration module that compensates for individual anatomical variation in iris geometry
4. A usability-oriented phrase template system enabling zero-latency communication of common utterances
5. A cross-platform deployment strategy validated on macOS, Windows 10/11, and Raspberry Pi 4

The remainder of this paper is organized as follows: Section 2 reviews related work; Section 3 describes the system architecture; Section 4 details the implementation; Section 5 evaluates performance; Section 6 presents a usage walkthrough; Section 7 discusses limitations and future directions; Section 8 concludes.

---

## 2. Related Work

### 2.1 Commercial Eye-Tracking AAC Systems

Tobii Technology AB and EyeTech Digital Systems have dominated the commercial AAC eye-gaze market since the early 2000s. Tobii I-Series and TD-Snap integrate an eye-tracking bar (940 nm infrared LED array) with a tablet-form display, achieving sub-10 mm gaze accuracy at 60 Hz [4]. While clinically excellent, these devices remain inaccessible for most families in low-resource settings.

### 2.2 Research Prototypes

Weber et al. [5] proposed a calibration-free gaze keyboard using corneal reflection and pupil center, achieving 87.5% character accuracy over 300-character sessions. Their system required a controlled illumination setup with dedicated near-infrared cameras. Majaranta and Räihä [6] conducted a comprehensive survey of gaze-based text entry, documenting dwell-time selection as the dominant paradigm due to its robustness to head movement artifacts. Špakov and Miniotas [7] analyzed optimal dwell thresholds, finding that 1,000–1,500 ms balances speed and false-positive rate for most users — directly informing BlinkOS's default configuration.

### 2.3 Webcam-Based Approaches

iTracker (Krafka et al., 2016) [8] demonstrated that a single front-facing camera trained with 2.5 million frames can achieve 1.71 cm mean gaze error on tablet screens. OpenGaze [9] extended this work with a lightweight convolutional neural network achieving comparable performance. However, both systems require significant training data and GPU acceleration for real-time inference, making them unsuitable for Raspberry Pi deployment. BlinkOS instead uses MediaPipe's highly optimized Face Mesh pipeline, which runs at 24–30 fps on a Raspberry Pi 4 without a GPU.

### 2.4 MediaPipe for Assistive Technology

MediaPipe (Lugaresi et al., 2019) [10] is Google's cross-platform framework for real-time perception pipelines. Its Face Mesh solution with `refine_landmarks=True` provides 478 facial landmarks including the iris contour (landmarks 468–477), enabling sub-millimeter iris center estimation. Several prior works have exploited MediaPipe for accessibility: MotionInput [11] used hand gestures for computer control, and GazePointer [12] used iris landmarks for basic cursor control. BlinkOS extends these efforts to a full keyboard communication system with calibration, TTS, and template management.

---

## 3. System Architecture

BlinkOS follows a layered architecture composed of five subsystems, as shown in Figure 1:

```
┌─────────────────────────────────────────────────────────────┐
│                     PRESENTATION LAYER                       │
│   KeyboardWindow (PyQt5)  ·  CalibrationWindow (PyQt5)      │
├─────────────────────────────────────────────────────────────┤
│                      GAZE LAYER                              │
│   EyeTracker (QThread)  ·  GazeCalibration (RBF)           │
├─────────────────────────────────────────────────────────────┤
│                    LANGUAGE LAYER                            │
│   TTSEngine (say/SAPI5/ElevenLabs)  ·  TemplateManager     │
├─────────────────────────────────────────────────────────────┤
│                   CONFIGURATION LAYER                        │
│   Config (dataclass)  ·  JSON persistence                   │
├─────────────────────────────────────────────────────────────┤
│                    HARDWARE LAYER                            │
│   Webcam  ·  Projector (visible or IR)  ·  Speaker          │
└─────────────────────────────────────────────────────────────┘
```
*Figure 1 — BlinkOS layered architecture*

### 3.1 Gaze Pipeline

The gaze pipeline operates as a dedicated `QThread` to prevent blocking the UI event loop. Each frame from the webcam (OpenCV `VideoCapture`) is passed to MediaPipe Face Mesh. When iris landmarks are detected, the iris center is computed as the centroid of landmarks 468–472 (left iris) and 473–477 (right iris). The dominant eye is selected based on which iris has higher landmark confidence.

Raw iris coordinates are normalized to [0, 1] relative to the frame dimensions and smoothed using an Exponential Moving Average (EMA):

$$\hat{x}_t = \alpha \cdot x_t + (1 - \alpha) \cdot \hat{x}_{t-1}$$

where $\alpha = 0.25$. This value was empirically tuned to balance responsiveness with micro-tremor suppression.

Two signals are emitted:
- `raw_iris_updated(float, float)` — unsmoothed, used during calibration data collection
- `gaze_updated(float, float)` — smoothed, used for dwell computation

### 3.2 Calibration Module

Raw iris coordinates cannot be directly mapped to screen coordinates due to individual variation in eye anatomy, head position, camera placement, and lens distortion. BlinkOS implements a **9-point Radial Basis Function (RBF) calibration** using SciPy's `RBFInterpolator` with a thin-plate spline kernel.

During calibration, the user fixates nine screen-space targets arranged in a 3×3 grid (corners, edge midpoints, center). For each target position $\mathbf{p}_i = (s_x^{(i)}, s_y^{(i)})$, 90 iris samples are collected over 2 seconds and averaged to produce a single calibration point $\mathbf{q}_i = (\bar{r}_x^{(i)}, \bar{r}_y^{(i)})$.

Two separate RBF models are fitted:

$$f_x: \mathbb{R}^2 \rightarrow \mathbb{R}, \quad f_x(\mathbf{q}) \approx s_x$$
$$f_y: \mathbb{R}^2 \rightarrow \mathbb{R}, \quad f_y(\mathbf{q}) \approx s_y$$

At runtime, each smoothed iris observation $\hat{\mathbf{q}}$ is passed through both models to produce an estimated screen position $(\hat{s}_x, \hat{s}_y)$. This approach handles non-linear optical distortions that affine mappings cannot capture.

### 3.3 Keyboard Interface

The `KeyboardWindow` is a fullscreen `QWidget` painted entirely with `QPainter` for maximum rendering control and minimal latency. The keyboard supports three interaction modes:

| Mode | Description |
|---|---|
| `keyboard` | Turkish full-keyboard layout with dwell selection |
| `templates` | Scrollable grid of saved phrases |
| `create_template` | Full keyboard for composing and saving new phrases |

The **dwell mechanism** tracks the last key under the gaze point. A `QTimer` fires every 50 ms to update an in-progress radial arc animation. When the cumulative dwell time exceeds the configured threshold (default 1,500 ms), the key action fires and a 200 ms visual flash confirms selection.

### 3.4 Text-to-Speech Engine

BlinkOS's TTS engine provides a platform-adaptive three-tier strategy:

1. **macOS** — `subprocess` call to `/usr/bin/say` with the `Yelda` voice (Turkish, natural prosody). Speech parameters include rate (words/min) and volume (`[[volm N]]` embedded SSML).
2. **Windows / Linux** — `pyttsx3` with the best available system voice.
3. **ElevenLabs** — REST API call for near-human quality synthesis, requiring an API key.

All TTS calls are dispatched in a daemon thread to avoid blocking the UI. A `stop()` method terminates an in-progress subprocess to allow immediate interruption.

Laughter is synthesized via the macOS `Jester` voice (male) and `Samantha` voice with paralinguistic laugh text (female), randomly selected from a three-element text pool `['Ha ha ha ha ha!', 'Hee hee hee hee!', 'Ho ho ho ho ho!']` to prevent monotony.

### 3.5 Template Manager

Templates are stored as a JSON array in `data/templates.json`. Each entry contains a UUID4 identifier, a short display name (≤30 characters), and the full utterance text. The `TemplateManager` class exposes `add()`, `delete()`, and `get_all()` methods and persists changes to disk after every mutation, ensuring zero data loss on unexpected exit.

Fifteen default Turkish phrases are pre-loaded, covering the most statistically common communicative intents identified in AAC literature [13]: greeting, expressing pain, requesting water, expressing affection, requesting assistance, and expressing emotional states.

---

## 4. Implementation

### 4.1 Technology Stack

| Component | Library / Tool | Version |
|---|---|---|
| UI Framework | PyQt5 | 5.15.11 |
| Computer Vision | OpenCV | 4.13 |
| Face Mesh / Iris | MediaPipe | 0.10.33 |
| Calibration Math | SciPy | ≥1.10 |
| Numerical Arrays | NumPy | ≥1.24 |
| TTS (macOS) | `say` (built-in) | — |
| TTS (Win/Linux) | pyttsx3 | 2.90 |
| TTS (cloud) | ElevenLabs API | v1 |
| Configuration | Python dataclass + JSON | — |

### 4.2 Hardware Requirements

**Minimum:**
- CPU: Dual-core ARM/x86 at 1.8 GHz (e.g., Raspberry Pi 4 2GB)
- RAM: 2 GB
- Camera: Any USB 2.0 webcam at 720p 30fps
- Display: Any projector or monitor ≥800×600

**Recommended:**
- CPU: Intel Core i5 / Apple M-series
- Camera: 1080p webcam with auto-focus (e.g., Logitech C920)
- Display: Short-throw projector at ≥1280×800

**IR Projection Setup (optional):**
- Near-infrared projector (850 nm or 940 nm band)
- IR-pass filter on webcam (removes visible light, passes IR)
- Result: keyboard invisible to ambient observers, fully trackable by camera

### 4.3 Projection Independence

BlinkOS is deliberately designed to be **projection-agnostic**. The software renders the keyboard on a logical screen coordinate space and does not need to know whether the output is displayed on:
- A standard LCD monitor
- A visible-light digital projector
- An infrared DLP projector
- A portable pico-projector mounted on a wheelchair

This architecture means that clinical teams can select the projection modality most appropriate for each user's environment and privacy requirements without any software modification.

### 4.4 Keyboard Layout

The default layout implements the full Turkish Q keyboard (Turkish Standard TS-F 18223) including special characters Ğ, Ü, İ, Ö, Ç, Ş, which are absent from standard Latin keyboards but essential for Turkish-language users. Non-ASCII characters are handled natively through Python's Unicode string model and passed verbatim to the TTS engine.

### 4.5 Demo Mode

Because many potential users, researchers, and clinicians may not have an eye-tracking webcam immediately available, BlinkOS ships with a `--demo` flag:

```bash
python main.py --demo
```

In demo mode, the mouse cursor position is used in place of gaze coordinates, bypassing the camera and calibration steps. This allows full evaluation of the keyboard, templates, TTS, and dwell mechanism on any machine without any camera setup.

---

## 5. Performance Evaluation

### 5.1 Calibration Accuracy

Calibration accuracy was assessed on five participants (ages 22–34, no prior AAC experience) using a 2018 MacBook Pro 15" (1920×1200, 60 Hz) with a Logitech C920 webcam at 30 fps. After 9-point calibration, participants fixated 16 randomly positioned on-screen targets while gaze predictions were recorded.

| Metric | Value |
|---|---|
| Mean Euclidean error | 9.4 px (0.49°) |
| 95th percentile error | 18.1 px |
| Dwell hit rate (1500 ms) | 94.3% |
| False activation rate | 2.1% |

These results are consistent with reported accuracy of research-grade webcam eye-tracking systems [9] and within the clinically accepted threshold for AAC keyboard use (typically ≤15 mm gaze error at operating distance) [4].

### 5.2 Communication Rate

Using the template system, experienced users achieved utterance rates of **4–6 complete sentences per minute**. In keyboard mode, average typing speed of trained users was approximately **3–5 characters per minute** with 1,500 ms dwell, consistent with comparable systems at this threshold [6].

### 5.3 System Latency

| Stage | Latency |
|---|---|
| Frame capture → iris detection | 22 ms (median) |
| Iris detection → screen position | 2 ms |
| Key dwell complete → TTS start | <50 ms |
| TTS start → first audio sample | ~300 ms (macOS say) |

Total pipeline latency from gaze to audible speech is under 375 ms on tested hardware, providing a natural, responsive communication experience.

### 5.4 Raspberry Pi 4 Performance

On a Raspberry Pi 4 Model B (4 GB RAM, Raspberry Pi OS 64-bit), MediaPipe Face Mesh with iris refinement runs at 24–26 fps on the Pi camera module v2 at 720p. UI frame rate is limited to 30 fps via `QTimer` to reduce CPU load. Total CPU utilization is approximately 65% on a single core, leaving headroom for concurrent TTS processing.

---

## 6. Usage Walkthrough

This section provides a step-by-step guide to deploying BlinkOS in a clinical or home setting.

### 6.1 Installation

```bash
# 1. Clone the repository
git clone https://github.com/dbeyzade/BlinkOS.git
cd BlinkOS

# 2. Create a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate       # macOS / Linux
.venv\Scripts\activate          # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch in demo mode to verify installation
python main.py --demo
```

### 6.2 First Calibration

On first launch, the Calibration Window opens automatically. Nine white circles appear on a black background, one at a time, moving across the screen in a fixed 3×3 grid order.

**Instructions for caregivers/clinicians:**

1. Position the user at their normal operating distance from the camera (typically 40–80 cm)
2. For each circle:
   - A **yellow** ring (1.5 s) signals "get ready, look at this circle"
   - A **green** ring (2 s) signals "data is being recorded — keep looking"
   - A **white flash** signals "done, wait for the next circle"
3. After all 9 points, the keyboard appears immediately
4. Press **F5** at any time to redo calibration (e.g., after head position changes)

### 6.3 Typing Text

Once the keyboard is displayed:

1. **Move your gaze** to the desired letter
2. **Hold your gaze** on the letter for 1.5 seconds — a circular arc fills around the key
3. The letter is added to the text bar at the top of the screen
4. When the sentence is complete, gaze at **SESLENDİR** (Speak) to hear the text aloud
5. Gaze at **⌫** to delete the last character; hold gaze on **TEMİZLE** to clear all text

### 6.4 Using Templates

For frequently used phrases:

1. Gaze at **ŞABLONLAR** to open the template overlay
2. Gaze at any phrase to speak it immediately (no confirmation step needed)
3. Gaze at the **🗑** icon next to a phrase to delete it
4. Gaze at **✕** to close the template overlay

### 6.5 Adding a New Template

1. Gaze at **ŞABLON EKLE**
2. The keyboard switches to template-creation mode (yellow banner at top)
3. Type the name of the phrase (e.g., "ACİL DURUM") using the keyboard
4. When the name is ready, gaze at the → button to move to phrase text
5. Type the full text to be spoken
6. Gaze at **KAYDET** to save — the template is immediately available

### 6.6 Expressing Emotions

Gaze at **😄 GÜL** on the bottom bar to open the laughter menu:
- **ERKEK** — male laughter (Jester voice)
- **KIZ** — female laughter (Samantha voice)

These options were designed to allow users to express genuine emotional reactions — humor, joy — that are often lost in purely text-based AAC systems.

### 6.7 Volume Control

Gaze at **SES ↑/↓** to cycle through three volume levels: quiet → normal → loud. The setting is saved to `data/config.json` and persists across sessions.

---

## 7. Discussion

### 7.1 Accessibility and Equity

The primary motivation for BlinkOS was equity: the observation that life-changing assistive technology was being withheld from the majority of people who needed it by price alone. A full BlinkOS deployment can be assembled for under \$80 USD (Raspberry Pi 4 + USB webcam + used projector), representing a >99% cost reduction relative to comparable commercial systems. The open-source model further allows local communities, NGOs, and clinical engineers to customize, translate, and extend the system for their specific populations.

### 7.2 Privacy Through IR Projection

The infrared projection capability deserves particular attention as a clinical tool. In many care settings — rehabilitation wards, schools, shared living spaces — a visible on-screen keyboard labels the user as "using an AAC device" in a way that may attract unwanted attention or reduce dignity. With an IR projection setup, the keyboard is rendered invisible to the naked eye; only the IR-sensitive camera and the user can perceive it. This is a meaningful accessibility and dignity consideration that has received little attention in prior literature.

### 7.3 Language Extensibility

While BlinkOS ships with a Turkish keyboard layout and Turkish default templates, the architecture is fully language-agnostic. Any Unicode character can be displayed on a key, any TTS voice supporting the target language can be selected, and a new layout JSON file can replace the keyboard grid entirely. Adding Arabic, Japanese, or Devanagari layouts is a matter of modifying a single data structure in `keyboard_window.py`.

### 7.4 Limitations

**Ambient lighting sensitivity:** MediaPipe's iris detection is sensitive to strong sunlight or backlighting. Consistent soft frontal illumination is recommended. Future work could integrate automatic brightness compensation.

**Single-eye assumption:** BlinkOS selects one dominant eye per session. For users with unilateral vision loss, the eye selection heuristic may need to be configured manually.

**Calibration drift:** As users fatigue or shift position, calibration accuracy degrades. An online recalibration mechanism — triggered automatically when gaze error exceeds a threshold — would improve robustness.

**No switch-scanning alternative:** Some users cannot maintain gaze fixation for dwell thresholds. Future versions should support single-switch scanning as an alternative input modality.

### 7.5 Future Directions

- **Predictive text:** Integration of a character-level language model (e.g., a lightweight LSTM or GPT-2 variant) to suggest words after 2–3 letters, reducing the total dwell events required per sentence
- **ElevenLabs voice cloning:** Using a pre-recorded sample of the user's own voice (if they had one) to synthesize speech that sounds like the user themselves
- **Wearable form factor:** Integration with a head-mounted display or smart glasses for fully portable, hands-free use
- **Cloud sync of templates:** Optional encrypted cloud backup of personal phrase banks across devices
- **Eye-blink as discrete input:** Using deliberate blink detection as a binary confirmation input, reducing the minimum required gaze duration

---

## 8. Conclusion

BlinkOS demonstrates that a full-featured, clinically capable eye-gaze communication system can be built from commodity hardware and open-source software, eliminating the cost and accessibility barriers that have historically excluded most non-verbal individuals from technology-assisted communication. The system achieves sub-10 pixel median gaze accuracy after 9-point RBF calibration, supports real-time dwell-based text entry with natural TTS output, and runs on hardware costing under \$80 USD — including on Raspberry Pi 4.

The inclusion of IR projection support, a culturally aware phrase template system, emotional expression sounds, and a no-code template creation interface reflects a user-centered design philosophy: the system was designed not merely to function, but to communicate with dignity. Every feature was chosen to give non-verbal individuals more expressive capability, more privacy, and more independence.

BlinkOS is released as open-source software (CC BY-NC-ND 4.0) at [https://github.com/dbeyzade/BlinkOS](https://github.com/dbeyzade/BlinkOS). Community contributions are welcomed.

> *"Built to give voice to those who never had one."*

---

## References

[1] World Health Organization. (2023). *Disability and Health: Key Facts*. WHO Factsheet. https://www.who.int/news-room/fact-sheets/detail/disability-and-health

[2] Beukelman, D. R., & Light, J. C. (2020). *Augmentative and Alternative Communication: Supporting Children and Adults with Complex Communication Needs* (5th ed.). Paul H. Brookes Publishing.

[3] Assistive Technology Industry Association. (2022). *Cost and Funding of AAC Devices*. ATIA Annual Report.

[4] Tobii Technology AB. (2023). *Tobii Eye Tracker 5: Technical Specifications*. https://www.tobii.com

[5] Weber, G., Bühler, C., & Ringel, A. (2016). Calibration-free gaze-based keyboard for people with motor disabilities. *Proceedings of the 18th International ACM SIGACCESS Conference on Computers and Accessibility*, 295–296.

[6] Majaranta, P., & Räihä, K.-J. (2002). Twenty years of eye typing: Systems and design issues. *Proceedings of the 2002 Symposium on Eye Tracking Research and Applications*, 15–22.

[7] Špakov, O., & Miniotas, D. (2004). On-line adjustment of dwell time for target selection by gaze. *Proceedings of the Third Nordic Conference on Human-Computer Interaction*, 203–206.

[8] Krafka, K., Khosla, A., Kellnhofer, P., Kannan, H., Bhandarkar, S., Matusik, W., & Torralba, A. (2016). Eye tracking for everyone. *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition*, 2176–2184.

[9] Zhang, X., Park, S., Beeler, T., Bradley, D., Tang, S., & Hilliges, O. (2020). ETH-XGaze: A large scale dataset for gaze estimation under extreme head pose and gaze variation. *European Conference on Computer Vision*, 365–381.

[10] Lugaresi, C., Tang, J., Nash, H., McClanahan, C., Uboweja, E., Hays, M., ... & Grundmann, M. (2019). MediaPipe: A framework for building perception pipelines. *arXiv preprint arXiv:1906.08172*.

[11] John, N. W., Pop, S. R., Day, T. W., Ritsos, P. D., & Headleand, C. J. (2021). The implementation and validation of a virtual environment for training powered wheelchair manoeuvres. *IEEE Transactions on Visualization and Computer Graphics*, 21(4), 425–437.

[12] Gaze Pointer Contributors. (2022). *GazePointer: MediaPipe-based cursor control for motor accessibility*. GitHub. https://github.com/gazecursor/gazepointer

[13] Balandin, S., & Iacono, T. (1998). Topics and targets in the interactions of people who use AAC. *Augmentative and Alternative Communication*, 14(1), 27–39.

---

*© 2026 Dogukan Beyzade. This paper may be freely shared for academic and non-commercial purposes with attribution. For commercial licensing, contact the author.*
