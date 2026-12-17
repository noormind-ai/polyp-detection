// Farsi translations, gettext-style: the English source string is the lookup
// key (same convention used in OrganAI's translations, kept consistent here).
export const FA: Record<string, string> = {

  // --- Doctor screen: the live view on a second monitor (DoctorScreen) ---
  "Doctor screen": "نمایشگر پزشک",
  "Open doctor screen": "باز کردن نمایشگر پزشک",
  "Close doctor screen": "بستن نمایشگر پزشک",
  "Open doctor view there": "باز کردن نمای پزشک روی همان نمایشگر",
  "Open doctor window here": "باز کردن پنجرهٔ پزشک همین‌جا",
  "Which display is the doctor's?": "کدام نمایشگر مال پزشک است؟",
  "this one": "همین",
  "built-in": "داخلی",
  "primary": "اصلی",
  "Session stopped": "نشست متوقف شد",
  "Press Full screen inside the doctor window — a browser won't do that for a window it just opened.":
    "در پنجرهٔ پزشک دکمهٔ تمام‌صفحه را بزنید — مرورگر این کار را برای پنجره‌ای که تازه باز کرده انجام نمی‌دهد.",
  "This browser can't put a window on a display you choose. Drag the doctor window onto the other monitor, then press Full screen inside it.":
    "این مرورگر نمی‌تواند پنجره را روی نمایشگر دلخواه شما بگذارد. پنجرهٔ پزشک را با ماوس به نمایشگر دیگر بکشید و بعد در آن دکمهٔ تمام‌صفحه را بزنید.",
  "Only one display is connected — the doctor view opened on this one.":
    "فقط یک نمایشگر متصل است — نمای پزشک روی همین باز شد.",
  "Permission to use the other display wasn't given. You can still open the doctor window here and drag it across, or allow 'Window management' for this site in the browser's site settings.":
    "اجازهٔ استفاده از نمایشگر دیگر داده نشد. می‌توانید پنجرهٔ پزشک را همین‌جا باز کنید و با ماوس به نمایشگر دیگر بکشید، یا در تنظیمات سایت در مرورگر، «مدیریت پنجره‌ها» را برای این سایت مجاز کنید.",
  "The displays changed — if the doctor window moved, close it and open it again.":
    "نمایشگرها تغییر کردند — اگر پنجرهٔ پزشک جابه‌جا شده، آن را ببندید و دوباره باز کنید.",
  "The browser blocked the second window. Allow pop-ups for this site and try again.":
    "مرورگر پنجرهٔ دوم را مسدود کرد. برای این سایت پنجره‌های بازشو را مجاز کنید و دوباره تلاش کنید.",

  // --- Latency readout (LatencyHud) ---
  // The compact overlay (fullscreen view, doctor's monitor) is deliberately
  // NOT translated -- its labels (rtt/srv/rcv/enc/...) and units (ms/KB/%/px)
  // are plain English literals in LatencyHud.tsx's compact branch, in both
  // languages, on purpose: it sits over the live picture and has to read at
  // a glance, and "میلی‌ثانیه" is no faster to glance-read than "ms". Only
  // the full debug grid below this overlay (the non-compact render) goes
  // through t() at all.
  "Show latency numbers on the full-screen view": "نمایش اعداد تاخیر روی نمای تمام‌صفحه",
  "Minimum send quality (floor)": "حداقل کیفیت ارسال (کف)",
  "The JPEG quality the picture never drops below, even on a bad uplink. Lower risks a blockier image; higher risks missing the fps floor above instead.":
    "کیفیت JPEG که تصویر هرگز از آن پایین‌تر نمی‌رود، حتی روی یک آپ‌لینک ضعیف. کم کردن آن ریسک تصویر بلوکی‌تر دارد؛ زیاد کردن آن ریسک نرسیدن به کف فریم‌بر‌ثانیهٔ بالا را دارد.",

  // --- Captured-frame strip over the fullscreen picture (CaptureStrip) ---
  "Captured frames": "فریم‌های ثبت‌شده",
  "Bigger frames": "فریم‌های بزرگ‌تر",
  "Smaller frames": "فریم‌های کوچک‌تر",
  "Captured {ago} ago": "{ago} پیش ثبت شد",
  "not uploaded": "ارسال نشده",
  "Dr": "پزشک",
  "Bottom": "پایین",
  "Top": "بالا",
  "Right": "راست",
  "Off": "خاموش",
  // --- Save-video prompt when a file is replayed through the live pipeline ---
  "Save video for this clip?": "ویدیوی این کلیپ ذخیره شود؟",
  "A replay can be recorded to the server exactly like a live procedure. Frames you capture for feedback are saved either way.": "پخش دوباره می‌تواند دقیقاً مانند یک پروسیجر زنده روی سرور ضبط شود. فریم‌هایی که برای بازخورد ثبت می‌کنید، در هر حال ذخیره می‌شوند.",
  "Save video": "ذخیرهٔ ویدیو",
  "Don't save": "ذخیره نکن",

  // --- Write report (report-generation side app) ---
  "Write report": "نوشتن گزارش",
  "Dictate a colonoscopy or endoscopy report, section by section":
    "دیکته گزارش کولونوسکوپی یا آندوسکوپی، بخش به بخش",
  "Saved Video": "ویدیوی ذخیره‌شده",
  "Replay a clip through the live pipeline": "پخش دوباره یک کلیپ از مسیر پردازش زنده",
  "Saved video, live camera and screen share all run the same pipeline — each starts a session when you open it.": "ویدیوی ذخیره‌شده، دوربین زنده و اشتراک صفحه همگی از یک مسیر پردازش عبور می‌کنند — هرکدام با باز شدن، یک نشست آغاز می‌کند.",
  "Test window": "بازهٔ آزمایش",
  "Clear": "پاک کردن",
  "Run the window again": "اجرای دوبارهٔ بازه",
  "Run the window from its start": "اجرای بازه از ابتدای آن",
  "Stopped at the end of the window. Change the persistence setting and run it again for the second pass.": "در پایان بازه متوقف شد. تنظیم پایداری را تغییر دهید و برای اجرای دوم دوباره آن را اجرا کنید.",
  "Seeks to the start when the clip is loaded and stops at the end. Persistence counters reset each run.": "با بارگذاری کلیپ به ابتدای بازه می‌رود و در پایان متوقف می‌شود. شمارنده‌های پایداری در هر اجرا صفر می‌شوند.",
  "Empty = play the whole clip. Set both to replay identical frames with persistence on and off.": "خالی = پخش کل کلیپ. برای پخش دوبارهٔ فریم‌های یکسان با پایداری روشن و خاموش، هر دو را پر کنید.",
  "From this computer": "از این رایانه",
  "Use a clip from this computer": "استفاده از کلیپی در این رایانه",
  "Your clip: {name}": "کلیپ شما: {name}",
  "Replay a saved clip": "پخش دوبارهٔ یک کلیپ ذخیره‌شده",
  "A bundled clip, a session already recorded here, or a file from this computer. All three go through the same pipeline a capture card drives — which is what makes a replay a rehearsal rather than a preview.": "یک کلیپ همراه برنامه، نشستی که پیش‌تر همین‌جا ضبط شده، یا فایلی از این رایانه. هر سه از همان مسیری عبور می‌کنند که کارت تصویربرداری هدایت می‌کند — و همین است که پخش دوباره را به تمرین تبدیل می‌کند، نه پیش‌نمایش.",
  "Use a real camera instead": "به جای آن از دوربین واقعی استفاده کنید",
  "Polyp Detection AI": "هوش مصنوعی تشخیص پولیپ",
  "Real-time colonoscopy polyp detection · YOLOv5 · Kvasir-SEG · mAP50 0.93": "تشخیص بلادرنگ پولیپ در کولونوسکوپی · YOLOv5 · Kvasir-SEG · mAP50 0.93",
  "Backend error {status}: {text}": "خطای بک‌اند {status}: {text}",
  "Cannot reach backend at {API}. Is uvicorn running?": "دسترسی به بک‌اند در {API} ممکن نیست. آیا uvicorn در حال اجراست؟",
  "Inference failed. Check backend logs.": "استنتاج ناموفق بود. لاگ‌های بک‌اند را بررسی کنید.",
  "GPU ready · Model loaded · T4 active": "GPU آماده · مدل بارگذاری شده · T4 فعال",
  "End Session": "پایان نشست",
  "Upload Video": "بارگذاری ویدیو",
  "Analyse a recorded colonoscopy clip": "تحلیل یک کلیپ کولونوسکوپی ضبط‌شده",
  "Real-time": "بلادرنگ",
  "Frame-by-frame · ~600ms/frame": "فریم‌به‌فریم · حدود 600 میلی‌ثانیه بر فریم",
  "Live Camera": "دوربین زنده",
  "Webcam, phone, or capture card": "وب‌کم، گوشی یا کارت کپچر",
  "Screen Share": "اشتراک‌گذاری صفحه",
  "Share a window/screen instead of a device": "به‌جای دستگاه، یک پنجره یا صفحه را به اشتراک بگذارید",
  "← Back": "→ بازگشت",
  "Running inference on Modal...": "در حال اجرای استنتاج روی Modal...",
  "Inference complete · {frames} frames · {fps} fps": "استنتاج کامل شد · {frames} فریم · {fps} فریم بر ثانیه",
  "Try another video": "امتحان یک ویدیوی دیگر",
  "Ground Truth Labels": "برچسب‌های مرجع (Ground Truth)",
  "Remove": "حذف",
  "Want to compare with ground truth?": "می‌خواهید با برچسب‌های مرجع (Ground Truth) مقایسه کنید؟",
  "Load GT JSON": "بارگذاری JSON مرجع (GT)",
  "Upload another video": "بارگذاری ویدیوی دیگر",
  "Upload video": "بارگذاری ویدیو",
  "Try a demo": "امتحان نمونه",
  "Drop a colonoscopy video here": "ویدیوی کولونوسکوپی را اینجا رها کنید",
  "MP4 · MOV · max 500 MB": "MP4 · MOV · حداکثر 500 مگابایت",
  "Requesting T4 GPU on Modal...": "در حال درخواست GPU T4 روی Modal...",
  "Container provisioning...": "در حال آماده‌سازی کانتینر...",
  "Loading runtime environment...": "در حال بارگذاری محیط اجرا...",
  "Downloading model weights (50 MB)...": "در حال دانلود وزن‌های مدل (50 مگابایت)...",
  "Loading YOLOv5 into GPU memory...": "در حال بارگذاری YOLOv5 در حافظه GPU...",
  "Warming up inference pipeline...": "در حال آماده‌سازی پایپ‌لاین استنتاج...",
  "Starting GPU session": "در حال شروع نشست GPU",
  "Cold start ~15s · Warm starts are instant · Stop with modal app stop polyp-detection": "شروع سرد حدود ۱۵ ثانیه · شروع گرم آنی است · توقف با modal app stop polyp-detection",
  "Sequence 1": "سکانس 1",
  "Sequence 2": "سکانس 2",
  "Sequence 3": "سکانس 3",
  "Positive — polyp visible throughout (53 frames)": "مثبت — پولیپ در تمام مدت قابل مشاهده است (53 فریم)",
  "Intermittent — polyp appears in 135/206 frames": "متناوب — پولیپ در 135/206 فریم دیده می‌شود",
  "Positive — polyp visible in 259/273 frames": "مثبت — پولیپ در 259/273 فریم قابل مشاهده است",
  "Choose a demo clip to run inference on:": "یک کلیپ نمونه برای اجرای استنتاج انتخاب کنید:",
  "Loading…": "در حال بارگذاری…",
  "connecting": "در حال اتصال",
  "⌨ No keyboard? Type with the mouse": "صفحه‌کلید ندارید؟ با ماوس تایپ کنید",
  "Typing into: {field}": "نوشتن در: {field}",
  "connected": "متصل",
  "error": "خطا",
  "closed ({code})": "بسته شد ({code})",
  "reconnecting… ({code})": "در حال اتصال مجدد… ({code})",
  "open": "متصل",
  "reconnecting": "در حال اتصال مجدد",
  "fallback": "ناموفق",
  "WebRTC kept failing, switched to JPEG": "WebRTC چند بار وصل نشد، به JPEG تغییر کرد",
  "No picture from the capture device — reopening it.": "تصویری از دستگاه دریافت نمی‌شود — در حال باز کردن دوباره.",
  "Polyp detected": "پولیپ شناسایی شد",
  "No AI detection": "تشخیص هوش مصنوعی فعال نیست",
  "AI is starting…": "هوش مصنوعی در حال راه‌اندازی است…",
  "Connection lost — reconnecting…": "اتصال قطع شد — در حال اتصال مجدد…",
  "No results from the server": "نتیجه‌ای از سرور نمی‌رسد",
  "Stop": "توقف",
  "Hide": "پنهان کردن",
  "Show": "نمایش",
  "Full screen": "تمام‌صفحه",
  "Exit full screen": "خروج از تمام‌صفحه",
  "Frames sent": "فریم‌های ارسال‌شده",
  "Responses back": "پاسخ‌های دریافتی",
  "Modal latency (avg)": "تأخیر Modal (میانگین)",
  "{avgMs} ms": "{avgMs} میلی‌ثانیه",
  "{ms} ms": "{ms} میلی‌ثانیه",
  "{fps} fps": "{fps} فریم بر ثانیه",
  "Round trip (avg)": "رفت‌وبرگشت (میانگین)",
  "server": "سرور",
  "network": "شبکه",
  "Analysed": "تحلیل‌شده",
  "— of which server": "— سهم سرور",
  "— of which network": "— سهم شبکه",
  "   · of which resize": "   · سهم تغییر اندازه",
  "Uplink (measured)": "اتصال خروجی (اندازه‌گیری‌شده)",
  "{mbps} Mbps": "{mbps} مگابیت بر ثانیه",
  "Slow uplink measured — a slow start, or an uploading recording lagging behind, is likely why.":
    "اتصال خروجی کند اندازه‌گیری شد — به احتمال زیاد دلیل شروع کند یا تأخیر بارگذاری ضبط، همین است.",
  "Frames scaled to {width}px before sending · one frame in flight at a time · ~{rtt}ms round trip ({server}ms of it server-side)": "فریم‌ها پیش از ارسال به عرض {width} پیکسل تغییر اندازه می‌یابند · در هر لحظه فقط یک فریم در حال ارسال است · رفت‌وبرگشت حدود {rtt} میلی‌ثانیه ({server} میلی‌ثانیه آن در سرور)",
  "Error": "خطا",
  "Plays continuously — right panel shows the last analyzed frame": "پخش پیوسته — پنل مقابل، آخرین فریم تحلیل‌شده را نشان می‌دهد",
  "Live · {speed}x · no lag": "زنده · {speed}x · بدون تأخیر",
  // Kept alongside the {rtt} version below rather than renamed -- RealtimePlayer.tsx
  // still uses this exact {avgMs} key and shouldn't lose its Farsi translation.
  "Detected · ~{avgMs}ms behind live": "شناسایی‌شده · حدود {avgMs} میلی‌ثانیه عقب‌تر از تصویر زنده",
  "Detected · ~{rtt}ms behind live": "شناسایی‌شده · حدود {rtt} میلی‌ثانیه عقب‌تر از تصویر زنده",
  "Playback speed": "سرعت پخش",
  "slower playback = less motion between frames = the two panels drift apart less": "پخش آهسته‌تر = حرکت کمتر بین فریم‌ها = فاصله کمتر بین دو پنل",
  "← Load different video": "→ بارگذاری ویدیوی دیگر",
  "Frames scaled to {width}px before sending · one frame in flight at a time": "فریم‌ها پیش از ارسال به عرض {width} پیکسل تغییر اندازه می‌یابند · در هر لحظه فقط یک فریم در حال ارسال است",
  "polyp  {conf}%": "پولیپ  {conf}%",
  "Camera is already in use by another app on this computer (e.g. ColnoSpy). Close that app's connection to the device, or use a different capture device, then try again.": "دوربین هم‌اکنون توسط برنامه دیگری روی این رایانه در حال استفاده است (مثلاً ColnoSpy). اتصال آن برنامه به دستگاه را قطع کنید یا از دستگاه تصویربرداری دیگری استفاده کنید و سپس دوباره تلاش کنید.",
  "Selected camera is no longer available — it may have been unplugged or disabled. Reopen the device list and pick again.": "دوربین انتخاب‌شده دیگر در دسترس نیست — ممکن است جدا یا غیرفعال شده باشد. فهرست دستگاه‌ها را دوباره باز کنید و مجدداً انتخاب کنید.",
  "Camera access was denied. Allow camera permission for this site in the browser settings and reload.": "دسترسی به دوربین رد شد. در تنظیمات مرورگر، مجوز دوربین را برای این سایت فعال کنید و صفحه را دوباره بارگذاری کنید.",
  "Camera {id}": "دوربین {id}",
  "This page isn't served over HTTPS (or localhost) — browsers block camera access on insecure origins. Open it via https:// or localhost for the camera to work.": "این صفحه از طریق HTTPS (یا localhost) ارائه نمی‌شود — مرورگرها دسترسی به دوربین را در مبدأهای ناامن مسدود می‌کنند. برای کارکرد دوربین، صفحه را از طریق https:// یا localhost باز کنید.",
  "Share a screen or window": "اشتراک‌گذاری صفحه یا پنجره",
  "Pick the window or monitor showing your video feed (e.g. ColnoSpy). Works even when the capture device itself is locked by another app.": "پنجره یا نمایشگری را که تصویر ویدیویی شما را نشان می‌دهد انتخاب کنید (مثلاً ColnoSpy). حتی وقتی خود دستگاه تصویربرداری در اختیار برنامه دیگری باشد نیز کار می‌کند.",
  "Share a window": "اشتراک‌گذاری یک پنجره",
  "Share entire screen": "اشتراک‌گذاری کل صفحه",
  "Connect a camera": "اتصال دوربین",
  "Laptop webcam, phone camera (if this page is opened on the phone itself), or a USB/HDMI capture card — any of them show up below once you grant camera access.": "وب‌کم لپ‌تاپ، دوربین گوشی (اگر این صفحه روی خود گوشی باز شده باشد) یا کارت کپچر USB/HDMI — پس از اعطای دسترسی به دوربین، همه آن‌ها در پایین نمایش داده می‌شوند.",
  "Requesting access...": "در حال درخواست دسترسی...",
  "Choose a camera": "انتخاب دوربین",
  "Allow camera access": "اجازهٔ دسترسی به دوربین",
  "Opening camera…": "در حال باز کردن دوربین…",
  "Start camera": "شروع دوربین",
  "Checking camera modes…": "در حال بررسی حالت‌های دوربین…",
  "Checking camera modes… {step} ({i}/{total})": "در حال بررسی حالت‌های دوربین… {step} ({i}/{total})",
  "Scan all modes": "بررسی همهٔ حالت‌ها",
  "Scanning…": "در حال بررسی…",
  "Source {mode}": "منبع {mode}",
  "📺 Tutorials": "📺 آموزش‌ها",
  "Tutorials": "آموزش‌ها",
  "How to use the feedback panels": "راهنمای استفاده از پنل‌های بازخورد",
  "Two short guides to the feedback workflow. Nothing downloads until you press play.": "دو راهنمای کوتاه برای فرایند بازخورد. تا زمانی که پخش را نزنید چیزی دانلود نمی‌شود.",
  "A short guide to the feedback workflow. Nothing downloads until you press play.": "یک راهنمای کوتاه برای فرایند بازخورد. تا زمانی که پخش را نزنید چیزی دانلود نمی‌شود.",
  "No guides are available for this account.": "برای این حساب راهنمایی موجود نیست.",
  "Online — feedback during a live session": "آنلاین (live) — ثبت بازخورد به صورت زنده و همزمان با کولونوسکوپی",
  "Capturing a frame while the procedure is running: what the AI files on its own, and how to flag something it missed.": "ثبت یک فریم به صورت زنده و همزمان با کولونوسکوپی: چه چیزی را هوش مصنوعی خودش ذخیره می‌کند، و چگونه موردی را که از قلم افتاده علامت بزنید.",
  "Offline — reviewing what was captured": "آفلاین — برچسب‌زنی تصاویر جمع‌آوری‌شده",
  "Working through the review queue afterwards: confirming or rejecting each capture.": "برچسب زدن تصاویری که از قبل جمع‌آوری شده‌اند: تأیید یا رد هر مورد در صف بازبینی.",
  "Open in a new tab": "باز کردن در تب جدید",
  "Cameras": "دوربین‌ها",
  "Demo clips": "کلیپ‌های نمونه",
  "Select a source…": "یک منبع انتخاب کنید…",
  "Demo clip: {name}": "کلیپ نمونه: {name}",
  "← Stop demo clip": "→ توقف کلیپ نمونه",
  "No active stream — pick a device below.": "جریان فعالی وجود ندارد — یک دستگاه از فهرست پایین انتخاب کنید.",
  "Camera is in use by another app on this computer.": "دوربین توسط برنامه دیگری روی این رایانه در حال استفاده است.",
  "Share a window instead": "در عوض، یک پنجره به اشتراک بگذارید",
  "Share entire screen instead": "در عوض، کل صفحه را به اشتراک بگذارید",
  "Live · no lag": "زنده · بدون تأخیر",
  "Change capture region": "تغییر ناحیه تصویربرداری",
  "Select capture region": "انتخاب ناحیه تصویربرداری",
  "Reset (use full frame)": "بازنشانی (استفاده از کل فریم)",
  "Saved on this server": "ذخیره‌شده روی این سرور",
  // Source picker: one group per clinic day rather than one flat list.
  "Clinic · {day} ({n})": "درمانگاه · {day} ({n})",
  "Replaying recording: {name}": "پخش مجدد ضبط: {name}",
  "← Stop replay": "→ توقف پخش مجدد",
  "Crop to the picture area": "برش به ناحیه تصویر",
  "{pct}% of the frame is border": "{pct}٪ فریم حاشیه است",
  "Show what is cropped": "نمایش بخش حذف‌شده",
  "Hide what is cropped": "پنهان کردن بخش حذف‌شده",
  "No border to crop — measured {pct}%, needs {min}%":
    "حاشیه‌ای برای برش نیست — اندازه‌گیری {pct}٪، حداقل لازم {min}٪",
  "measuring…": "در حال اندازه‌گیری…",
  "Red is dropped before inference — {pct}% of the frame":
    "بخش قرمز پیش از استنتاج حذف می‌شود — {pct}٪ فریم",
  "← Disconnect camera": "→ قطع اتصال دوربین",
  "← Disconnect screen share": "→ قطع اشتراک‌گذاری صفحه",
  "Drag a rectangle around just the video area, then release.": "یک مستطیل فقط دور ناحیه ویدیو بکشید و سپس رها کنید.",
  "Cancel": "انصراف",
  "Already open somewhere else": "در جایی دیگر در حال حاضر باز است",
  "This case is already being scanned from another tab, device, or the clinic PC. Starting a second one means two detectors sharing the same uplink.":
    "این مورد هم‌اکنون از تب، دستگاه یا رایانه دیگری در حال اسکن است. شروع یک جلسه دوم یعنی دو آشکارساز خروجی یکسانی را با هم به اشتراک می‌گذارند.",
  "Opened by {user}": "باز شده توسط {user}",
  "Opened by an unknown operator": "باز شده توسط اپراتور نامشخص",
  "{age} · {engine}": "{age} · {engine}",
  "This will end {user}'s live procedure right now. Are you sure?":
    "این کار پروسیجر زنده {user} را همین الان پایان می‌دهد. مطمئن هستید؟",
  "Yes, stop it": "بله، متوقف شود",
  "Stopping…": "در حال توقف…",
  "Stop this session": "توقف این نشست",
  "Continue anyway": "به هر حال ادامه بده",
  "{n}s ago": "{n} ثانیه پیش",
  "{n}m ago": "{n} دقیقه پیش",
  "Frames scaled to {width}px before sending · one frame in flight at a time · ~{avgMs}ms round trip per frame": "فریم‌ها پیش از ارسال به عرض {width} پیکسل تغییر اندازه می‌یابند · در هر لحظه فقط یک فریم در حال ارسال است · رفت‌وبرگشت هر فریم حدود {avgMs} میلی‌ثانیه",
  "Frames with polyp: {n} / {total}": "فریم‌های دارای پولیپ: {n} / {total}",
  "Detection rate: {rate}%": "نرخ تشخیص: {rate}%",
  "Resolution: {width}×{height}": "وضوح تصویر: {width}×{height}",
  "Pause": "مکث",
  "Play": "پخش",
  "Speed": "سرعت",
  "predicted": "پیش‌بینی‌شده",
  "ground truth": "مرجع (Ground Truth)",
  "(no GT loaded)": "(فایل GT بارگذاری نشده)",
  "Home": "خانه",

  // Clinical feedback capture feature
  "Dr. found a polyp (AI missed it)": "پزشک پولیپی یافت (هوش مصنوعی تشخیص نداد)",
  "Checking what AI sees on this exact frame…": "در حال بررسی آنچه هوش مصنوعی در این فریم می‌بیند…",
  "AI also detected {n} box(es) on this frame — check before saving.": "هوش مصنوعی نیز {n} کادر در این فریم شناسایی کرده — پیش از ذخیره بررسی کنید.",
  "AI detected nothing on this exact frame — confirmed miss.": "هوش مصنوعی چیزی در این فریم شناسایی نکرد — عدم تشخیص تأیید شد.",
  "← 3s": "→ 3s",
  "← 1s": "→ 1s",
  "Clear box": "پاک کردن کادر",
  "Drag on the frame above to draw a box around the polyp (optional).": "برای کشیدن کادر دور پولیپ، روی تصویر بالا بکشید (اختیاری).",
  "Saving…": "در حال ذخیره…",
  "Save": "ذخیره",
  "Review queue": "صف بررسی",
  "Close": "بستن",
  "Nothing waiting for review.": "چیزی برای بررسی وجود ندارد.",
  "Green box is what the AI detected. Drag on the image to correct the box if needed, then confirm.": "کادر سبز چیزی است که هوش مصنوعی تشخیص داده. در صورت نیاز با کشیدن روی تصویر کادر را اصلاح کنید، سپس تأیید کنید.",
  "Reset to AI's box": "بازگشت به کادر هوش مصنوعی",
  "Who noticed this first?": "چه کسی ابتدا متوجه آن شد؟",
  "Dr. noticed it": "پزشک متوجه شد",
  "AI caught it, Dr. hadn't noticed yet": "هوش مصنوعی تشخیص داد، پزشک هنوز متوجه نشده بود",
  "Correct — real polyp": "درست — پولیپ واقعی",
  "Incorrect — false alarm": "نادرست — هشدار کاذب",
  "Choose who noticed it first before confirming.": "پیش از تأیید، مشخص کنید چه کسی ابتدا متوجه شد.",
  "Saved captures": "تصاویر ذخیره‌شده",
  "No captures saved yet.": "هنوز تصویری ذخیره نشده است.",
  "box": "کادر",
  "Confirmed polyps": "پولیپ‌های تأییدشده",
  "False alarms": "هشدارهای کاذب",
  "Sound on": "صدا روشن",
  "Sound off": "صدا خاموش",
  "Sound a short alert the moment a detection appears on screen, and stop when it goes — the same trigger as the box itself.":
    "به‌محض آن‌که تشخیصی روی تصویر ظاهر شود هشدار کوتاه صوتی پخش می‌شود و با محو شدن آن قطع می‌گردد — با همان شرطی که کادر را نمایش می‌دهد.",
  "for": "به مدت",
  "How long the alert sounds. It stops early if the detection leaves the screen first.":
    "مدت پخش هشدار. اگر تشخیص پیش از پایان آن از تصویر خارج شود، هشدار زودتر قطع می‌شود.",
  "Dr. found, AI missed": "پزشک یافت، هوش مصنوعی تشخیص نداد",
  "Dr. noticed first": "پزشک ابتدا متوجه شد",
  "AI caught it first": "هوش مصنوعی ابتدا تشخیص داد",
  "Case": "مورد",
  "Box: {x1},{y1} → {x2},{y2}": "کادر: {x1}،{y1} ← {x2}،{y2}",
  "No box drawn": "کادری رسم نشده",
  "AI detected {n} box(es) on this exact frame at capture time.": "هوش مصنوعی در زمان ثبت، {n} کادر در این فریم شناسایی کرده بود.",
  "AI detected nothing on this exact frame at capture time.": "هوش مصنوعی در زمان ثبت، چیزی در این فریم شناسایی نکرده بود.",
  "Delete this capture": "حذف این ثبت",
  "👁 Dr. found a polyp AI missed": "👁 پزشک پولیپی یافت که هوش مصنوعی ندید",
  "📋 Review AI detections": "📋 بررسی تشخیص‌های هوش مصنوعی",
  "🗂 Saved captures": "🗂 تصاویر ذخیره‌شده",
  "📋 Review queue": "📋 صف بررسی",
  "🗂 Feedback mode": "🗂 حالت بازخورد",

  // Inline always-visible feedback panel (bars of thumbnails, no button-to-open)
  "🤖 AI detected — needs review": "🤖 هوش مصنوعی تشخیص داد — نیاز به بررسی",
  "👁 Dr. found, AI missed": "👁 پزشک یافت، هوش مصنوعی تشخیص نداد",
  "Nothing yet.": "هنوز چیزی نیست.",
  "Review AI detection": "بررسی تشخیص هوش مصنوعی",
  "✓ Dr. already found this": "✓ پزشک قبلاً این را یافته بود",
  "✓ Dr. didn't notice at first — confirms correct": "✓ پزشک ابتدا متوجه نشده بود — درستی را تأیید می‌کند",
  "✗ Dr. says this is wrong": "✗ پزشک می‌گوید این نادرست است",
  "Green box is the AI's detection. Drag on the image to correct it if needed.": "کادر سبز، تشخیص هوش مصنوعی است. در صورت نیاز با کشیدن روی تصویر آن را اصلاح کنید.",

  // Inline review panel: auto-advancing queue, move/draw box editing, quick delete
  "Skip → next": "رد شدن ← بعدی",
  "Save box": "ذخیره کادر",
  "✓ All caught up — nothing waiting for review.": "✓ همه بررسی شد — چیزی در انتظار بررسی نیست.",
  "Green shows what the AI detected.": "سبز نشان‌دهنده تشخیص هوش مصنوعی است.",
  "Click inside the box to move it, or click empty space to draw a new one.": "برای جابه‌جایی، داخل کادر کلیک کنید؛ برای رسم کادر جدید، روی فضای خالی کلیک کنید.",
  "Finished · {speed}x": "پایان یافت · {speed}x",

  // Replay + manual false-positive capture + side-panel false-positive bar
  "↺ Replay": "↺ پخش دوباره",
  "↺ Restart": "↺ از ابتدا",

  // Noisy-frame filter — the classical quality gate in front of the AI.
  "⏹ Stop procedure": "⏹ توقف پروسیجر",
  "Stopped — nothing is being filed. Press start to resume.": "متوقف شد — چیزی ثبت نمی‌شود. برای ادامه، شروع را بزنید.",
  "Outside the patient — filing pauses, and resumes on its own.": "خارج از بدن بیمار — ثبت متوقف می‌شود و خودبه‌خود از سر گرفته می‌شود.",
  "Filing frames for review while the camera is in the colon.": "تا زمانی که دوربین داخل روده است، فریم‌ها برای بازبینی ثبت می‌شوند.",
  "Noisy-frame filter": "فیلتر فریم نویزی",

  // Noisy-frame filter: strictness levels.
  "⏸ Too noisy — not sent to the AI": "⏸ بیش از حد نویزی — به هوش مصنوعی ارسال نشد",
  "Off — every frame is sent to the AI.": "خاموش — همهٔ فریم‌ها به هوش مصنوعی ارسال می‌شوند.",
  "Strictness": "شدت فیلتر",
  "Gentle": "ملایم",
  "Medium": "متوسط",
  "Strong": "قوی",
  "Maximum": "بیشینه",
  "Rejected because: {reason}.": "دلیل رد شدن: {reason}.",
  "Catches {noisy}% of noisy frames · also skips {polyp}% of frames with a polyp": "{noisy}٪ از فریم‌های نویزی را می‌گیرد · همچنین {polyp}٪ از فریم‌های دارای پولیپ را رد می‌کند",
  "Off — every frame is sent to the AI. Turn it on to skip frames judged too noisy.": "خاموش — همهٔ فریم‌ها به هوش مصنوعی ارسال می‌شوند. برای رد کردن فریم‌های نویزی آن را روشن کنید.",
  "⏸ Frame too noisy — not sent to the AI": "⏸ فریم بیش از حد نویزی است — به هوش مصنوعی ارسال نشد",
  "Rejected because: {reason}. Detection resumes as soon as the picture is usable again.": "دلیل رد شدن: {reason}. به‌محض اینکه تصویر قابل استفاده شود، تشخیص از سر گرفته می‌شود.",
  "Picture usable · every frame going to the AI": "تصویر قابل استفاده است · همهٔ فریم‌ها به هوش مصنوعی می‌رود",
  "Too blurry": "بیش از حد تار",
  "Too dark": "بیش از حد تاریک",
  "Too much glare": "انعکاس نور بیش از حد",
  "Underexposed": "کم‌نور",
  "Overexposed": "پرنور",
  "OK": "مناسب",
  "Unverified: on 1,088 reviewed in-house frames this skipped 5.8% of frames a doctor marked as containing a polyp. Watch the numbers above against the picture before relying on it.": "تأییدنشده: روی ۱۰۸۸ فریم بازبینی‌شدهٔ داخلی، این فیلتر ۵.۸٪ از فریم‌هایی را که پزشک دارای پولیپ علامت زده بود رد کرد. پیش از اتکا به آن، اعداد بالا را با تصویر مقایسه کنید.",
  "Measuring clip length…": "در حال اندازه‌گیری طول کلیپ…",
  "Scrub the clip — detection keeps running from wherever you land.": "در کلیپ جلو و عقب بروید — تشخیص از همان جایی که می‌رسید ادامه پیدا می‌کند.",
  "🚫 Mark current AI box as false positive": "🚫 علامت‌گذاری کادر فعلی هوش مصنوعی به‌عنوان هشدار کاذب",
  "🚫 False positives": "🚫 هشدارهای کاذب",
  "Mark AI detection as false positive": "علامت‌گذاری تشخیص هوش مصنوعی به‌عنوان هشدار کاذب",
  "AI currently shows {n} box(es) here — save to record this as a false alarm.": "هوش مصنوعی هم‌اکنون {n} کادر اینجا نشان می‌دهد — برای ثبت این هشدار کاذب ذخیره کنید.",
  "AI shows nothing right now — if it flagged something moments ago, save anyway to record the false alarm.": "هوش مصنوعی در حال حاضر چیزی نشان نمی‌دهد — اگر لحظاتی پیش چیزی را علامت زده بود، برای ثبت هشدار کاذب باز هم ذخیره کنید.",
  "AI": "هوش مصنوعی",

  // Simplified 2-queue panel: compact labels, minimal chrome
  "🤖 AI detected": "🤖 هوش مصنوعی تشخیص داد",
  "✓ All caught up": "✓ همه بررسی شد",
  "✓ Confirm polyp": "✓ تأیید پولیپ",
  "✗ Not a polyp": "✗ پولیپ نیست",
  "▭ Flat lesion": "▭ ضایعه مسطح",
  "💾 Save": "💾 ذخیره",
  "🗑 Discard": "🗑 حذف",
  "Already reviewed": "بررسی‌شده",
  "Queue": "صف",

  // Sign-in — gates only the two modes that push a new video through the GPU
  "Sign in": "ورود",
  "Sign out": "خروج",
  "Signed in as {user}": "واردشده به‌عنوان {user}",
  "Create account": "ساخت حساب",
  "Username": "نام کاربری",
  "Password": "رمز عبور",
  "Invite code": "کد دعوت",
  "Please wait…": "لطفاً صبر کنید…",
  "Sign in to analyse your own video": "برای تحلیل ویدیوی خودتان وارد شوید",
  "Uploading runs the model on a GPU, so it needs an account. Live camera, screen share and the demo clips are open to everyone.":
    "بارگذاری ویدیو مدل را روی GPU اجرا می‌کند و به همین دلیل نیاز به حساب کاربری دارد. دوربین زنده، اشتراک صفحه و کلیپ‌های نمونه برای همه آزاد است.",
  "Accounts are issued by an administrator.": "حساب‌های کاربری توسط مدیر سامانه ایجاد می‌شوند.",
  "← Try a demo clip instead (no account needed)": "← به‌جای آن یک کلیپ نمونه ببینید (بدون نیاز به حساب)",
  "Sign-in failed.": "ورود ناموفق بود.",
  "Registration failed.": "ثبت‌نام ناموفق بود.",
  "Your session expired. Sign in again to upload.": "نشست شما منقضی شد. برای بارگذاری دوباره وارد شوید.",
  "🔒 Sign-in required": "🔒 نیازمند ورود",

  // Mode picker — no GPU runs until a live capture mode is opened
  "⚡ Starts a GPU session": "⚡ یک نشست GPU آغاز می‌کند",
  "Demo clips replay saved results instantly. Live camera and screen share start a GPU when you open them.":
    "کلیپ‌های نمونه بلافاصله نتایج ذخیره‌شده را پخش می‌کنند. دوربین زنده و اشتراک صفحه هنگام باز شدن، یک GPU راه‌اندازی می‌کنند.",
  "Frame-by-frame on a demo or your own clip": "فریم‌به‌فریم روی یک نمونه یا کلیپ خودتان",
  "Session timed out after 2 minutes idle — the GPU was released to save cost. Open live camera or screen share again to reconnect.":
    "نشست پس از ۲ دقیقه بی‌فعالیتی به پایان رسید — برای صرفه‌جویی در هزینه، GPU آزاد شد. برای اتصال مجدد، دوربین زنده یا اشتراک صفحه را دوباره باز کنید.",

  // Saved-result replay for the bundled demo clips
  "saved results · no GPU": "نتایج ذخیره‌شده · بدون GPU",
  "idle · nothing running": "بی‌کار · چیزی در حال اجرا نیست",
  "▶ Start procedure": "▶ شروع پروسیجر",
  "Confidence threshold": "آستانه اطمینان",
  "⬇ Save to my computer ({size})": "⬇ ذخیره در رایانه من ({size})",
  "Keep this tab open. Or save it to your computer now; the upload continues either way.":
    "این صفحه را باز نگه دارید. یا همین حالا در رایانه خود ذخیره کنید؛ بارگذاری در هر صورت ادامه می‌یابد.",
  "Uploading to the server…": "در حال بارگذاری روی سرور…",
  "Uploading… {done} of {total} pieces ({size} sent)": "در حال بارگذاری… {done} از {total} بخش ({size} ارسال شد)",
  "{n} upload retry so far — the connection dropped at least one request and resent it.": "تا الان {n} بار تلاش دوباره برای بارگذاری — اتصال حداقل یک درخواست را قطع کرد و دوباره ارسال شد.",
  "1 recording still uploading": "۱ ضبط هنوز در حال بارگذاری است",
  "{n} recordings still uploading": "{n} ضبط هنوز در حال بارگذاری هستند",
  "{done} of {total} sent": "{done} از {total} ارسال شد",
  "~{eta} left": "~{eta} باقی‌مانده",
  "{n} pieces uploaded so far": "{n} بخش تاکنون بارگذاری شده",
  "⏳ Waiting — the link is busy with a live procedure right now. Upload will resume the moment it's free.":
    "⏳ در انتظار — اتصال در حال حاضر مشغول یک پروسیجر زنده است. بارگذاری به محض آزاد شدن ادامه می‌یابد.",
  "⏳ Waiting — the link is busy with a live procedure right now. {n} saved pieces will resume uploading the moment it's free.":
    "⏳ در انتظار — اتصال در حال حاضر مشغول یک پروسیجر زنده است. {n} بخش ذخیره‌شده به محض آزاد شدن اتصال، بارگذاری خود را از سر می‌گیرند.",
  "{n} pieces saved, not yet sent": "{n} بخش ذخیره شده، هنوز ارسال نشده",
  "Only detections at or above this score are boxed and filed.":
    "فقط مواردی که امتیازشان از این حد بیشتر باشد کادر می‌گیرند و ثبت می‌شوند.",
  "⏹ Stop auto-capture": "⏹ توقف ثبت خودکار",
  "Detections are being filed for review.": "موارد شناسایی‌شده برای بازبینی ثبت می‌شوند.",
  "Detection is running, but nothing is filed until you start.":
    "تشخیص در حال اجراست، اما تا زمانی که شروع نکنید چیزی ثبت نمی‌شود.",
  "Position in the session recording": "جایگاه در ویدیوی ضبط‌شده جلسه",
  "Frames replayed": "فریم‌های پخش‌شده",
  "Detections precomputed once — this clip costs no GPU time":
    "تشخیص‌ها یک‌بار از پیش محاسبه شده‌اند — این کلیپ هیچ زمان GPU مصرف نمی‌کند",
  "Detected · saved result, in sync": "تشخیص‌شده · نتیجهٔ ذخیره‌شده، هم‌زمان",
  "Replaying detections computed once at {width}px — identical to a live run, without the GPU":
    "پخش تشخیص‌هایی که یک‌بار در {width} پیکسل محاسبه شده‌اند — مانند اجرای زنده، اما بدون GPU",
  "Saved results for this clip are missing. Run data/precompute_demos.py to generate them.":
    "نتایج ذخیره‌شدهٔ این کلیپ موجود نیست. برای ساخت آن‌ها data/precompute_demos.py را اجرا کنید.",

  // CPU inference engine picker
  "Where should inference run?": "استنتاج کجا اجرا شود؟",
  "Modal T4 (cloud GPU)": "Modal T4 (پردازنده گرافیکی ابری)",
  "Serverless · released after 2 min idle": "بدون سرور · پس از ۲ دقیقه بیکاری آزاد می‌شود",
  "~380ms per frame · round-trip to the US dominates": "حدود ۳۸۰ میلی‌ثانیه برای هر فریم · رفت و برگشت به آمریکا غالب است",
  "This server's CPU": "پردازندهٔ همین سرور",
  "this server's CPU": "پردازندهٔ همین سرور",
  "Runs on this server's CPU · no GPU, no cloud": "روی پردازندهٔ همین سرور اجرا می‌شود · بدون GPU و بدون ابر",
  "Runs on this server's GPU · no cloud": "روی GPU همین سرور اجرا می‌شود · بدون ابر",
  "⚡ Runs on this server's GPU": "⚡ روی GPU همین سرور اجرا می‌شود",
  "GPU ready · Model loaded · {cpu}": "GPU آماده · مدل بارگذاری شد · {cpu}",
  "this server's GPU": "GPU همین سرور",
  "Speed test only · will NOT detect polyps": "فقط سنجش سرعت · پولیپ را تشخیص نمی‌دهد",
  "🖥️ Runs on this server's CPU": "🖥️ روی پردازندهٔ همین سرور اجرا می‌شود",
  "CPU ready · Model loaded · {cpu}": "پردازنده آماده · مدل بارگذاری شد · {cpu}",
  "Starting CPU session": "در حال شروع نشست پردازنده",
  "Inference latency (avg)": "تأخیر استنتاج (میانگین)",
  "Opening the ONNX Runtime session...": "در حال باز کردن نشست ONNX Runtime...",
  "Reading model weights from disk...": "در حال خواندن وزن‌های مدل از دیسک...",

  // Session recording + playback. The triangles are direction-sensitive, so the
  // collapsed-state Farsi string points the other way — same treatment as "← Back".
  "● Record this session": "● ضبط این نشست",
  "■ Stop recording": "■ توقف ضبط",
  "Starting recording…": "در حال شروع ضبط…",
  "Saving recording…": "در حال ذخیرهٔ ضبط…",
  "REC {time}": "ضبط {time}",
  "{size} saved": "{size} ذخیره شد",
  "🔒 Sign in to record this session and play it back later.":
    "🔒 برای ضبط این نشست و پخش بعدی آن وارد شوید.",
  "This browser cannot record video. Use Chrome or Edge to save a session.":
    "این مرورگر قابلیت ضبط ویدیو ندارد. برای ذخیرهٔ نشست از Chrome یا Edge استفاده کنید.",
  "▸ Recordings from this session": "◂ ضبط‌های این نشست",
  "▾ Recordings from this session": "▾ ضبط‌های این نشست",
  "Recorded in this session": "ضبط‌شده در این نشست",
  "Saved recordings": "ضبط‌های ذخیره‌شده",
  "All recordings on this server": "همهٔ ضبط‌های این سرور",
  "{day} · {n} recordings": "{day} · {n} ضبط",
  "Hide the pieces that were stitched together": "پنهان‌کردن قطعه‌هایی که به هم دوخته شده‌اند",
  "Also show {n} pieces that were stitched together": "نمایش {n} قطعهٔ به‌هم‌دوخته‌شده",
  "Play back sessions recorded on this server": "پخش نشست‌هایی که روی این سرور ضبط شده‌اند",
  "🔒 Sign in to watch recorded sessions.": "🔒 برای تماشای نشست‌های ضبط‌شده وارد شوید.",
  "Refresh": "به‌روزرسانی",
  "Download": "دانلود",
  "Delete": "حذف",
  "Close player": "بستن پخش‌کننده",
  "Nothing recorded in this session yet. Press “Record this session” to start one.":
    "هنوز چیزی در این نشست ضبط نشده است. برای شروع، «ضبط این نشست» را بزنید.",
  "No sessions have been recorded on this server yet.":
    "هنوز هیچ نشستی روی این سرور ضبط نشده است.",
  "No video data was saved for this one.": "برای این مورد هیچ داده‌ای ذخیره نشده است.",
  "Could not load recordings from the server.": "بارگذاری ضبط‌ها از سرور ممکن نشد.",
  "Could not delete that recording.": "حذف این ضبط ممکن نشد.",
  "Delete this recording permanently? This cannot be undone.":
    "این ضبط برای همیشه حذف شود؟ این کار قابل بازگشت نیست.",
  "recording…": "در حال ضبط…",
  "saved": "ذخیره‌شده",
  "size limit": "به سقف حجم رسید",
  "interrupted": "قطع‌شده",
  "{duration} · {size}": "{duration} · {size}",
  "case {case}": "پرونده {case}",
  "case {case} · {when}": "پرونده {case} · {when}",
  "Clinical review": "بازبینی بالینی",


  // The one sign-in shared by the app and the review panel.
  "NoorMind":
    "نورمایند",
  "Continue":
    "ادامه",
  "An account here lets you upload and analyse video. Access to the clinical review panel is issued by an administrator.":
    "با این حساب می‌توانید ویدیو بارگذاری و تحلیل کنید. دسترسی به پنل بازبینی بالینی را مدیر سامانه صادر می‌کند.",
  "Choose your own password":
    "رمز عبور خودتان را انتخاب کنید",
  "New password":
    "رمز عبور جدید",
  "Repeat new password":
    "تکرار رمز عبور جدید",
  "Enter your username and password.":
    "نام کاربری و رمز عبور را وارد کنید.",
  "Choose a password, twice.":
    "رمز عبور را وارد کنید و یک بار تکرار کنید.",
  "Passwords do not match.":
    "رمز عبورها یکسان نیستند.",
  "At least 12 characters, using three of: lower case, upper case, digits, symbols.":
    "حداقل ۱۲ نویسه، شامل حداقل سه مورد از: حروف کوچک، حروف بزرگ، ارقام، نمادها.",
  "Save and continue":
    "ذخیره و ادامه",
  "This account cannot open the clinical review panel.":
    "این حساب اجازهٔ ورود به پنل بازبینی بالینی را ندارد.",
  "Could not open the clinical review panel. Sign in again.":
    "باز کردن پنل بازبینی بالینی ممکن نشد. دوباره وارد شوید.",
  "You are signed in as {user}. Review access is issued by an administrator.":
    "شما با نام {user} وارد شده‌اید. دسترسی بازبینی را مدیر سامانه صادر می‌کند.",
  "Sign in as someone else":
    "ورود با حساب دیگر",
  "Your session expired. Sign in again.":
    "نشست شما منقضی شد. دوباره وارد شوید.",
  "Sign in to continue.": "برای ادامه وارد شوید.",

  // The reviewer's callout on the landing screen. Arrows are flipped in Farsi,
  // same as "← Back" above.
  "Clinical review panel":
    "پنل بازبینی بالینی",
  "Administrator":
    "مدیر",
  "Read patient studies and record your findings":
    "مطالعات بیماران را ببینید و یافته‌های خود را ثبت کنید",
  "{done} of {total} studies reviewed in your open session":
    "{done} از {total} مطالعه در نشست باز شما بازبینی شده است",
  "Continue reviewing →":
    "ادامهٔ بازبینی ←",
  "Open the review panel →":
    "باز کردن پنل بازبینی ←",
  "This account uses a one-time password. Choose your own to continue.":
    "این حساب با رمز عبور یک‌بارمصرف ساخته شده است. پیش از ادامه، رمز عبور خود را تعیین کنید.",
  "Repeat password": "تکرار رمز عبور",
  // Out-of-body filter — the colour gate in front of the detector.
  "too dark to judge colour → outside": "تصویر برای قضاوت رنگ بیش از حد تاریک است → خارج از بدن",
  "green pushes inside · amber pushes outside": "سبز به سمت داخل بدن · کهربایی به سمت خارج از بدن",
  "in body": "داخل بدن",
  "out of body": "خارج از بدن",
  "still image, so no motion": "تصویر ثابت است، بنابراین حرکتی محاسبه نمی‌شود",
  "🚫 Out of body": "🚫 خارج از بدن",
  "🌫 Too noisy": "🌫 بیش از حد نویزی",
  "Out-of-body filter": "فیلتر خارج از بدن",
  "Turn off": "خاموش کردن",
  "Turn on": "روشن کردن",
  "Off — every frame is sent for inference, including frames where the camera is outside the patient.": "خاموش — همهٔ فریم‌ها برای استنتاج ارسال می‌شوند، از جمله فریم‌هایی که دوربین بیرون از بدن بیمار است.",
  "⏸ Out of body detected — no inference": "⏸ خارج از بدن تشخیص داده شد — استنتاجی انجام نمی‌شود",
  "The camera is outside the patient, so frames are not being sent to the detector. Detection resumes on its own once the scope is back inside.": "دوربین بیرون از بدن بیمار است، بنابراین فریم‌ها به هوش مصنوعی ارسال نمی‌شوند. به‌محض بازگشت آندوسکوپ به داخل، تشخیص به‌طور خودکار از سر گرفته می‌شود.",
  "Inside the colon · detector running": "داخل روده بزرگ · هوش مصنوعی در حال اجرا",
  "{n} frames skipped this session": "{n} فریم در این نشست رد شد",
  "Back inside — inference resumed": "بازگشت به داخل — استنتاج از سر گرفته شد",
  "Out of body — inference paused": "خارج از بدن — استنتاج متوقف شد",
  "Model performance": "کارایی مدل",
  "in use": "در حال استفاده",
  "{studies} studies from this archive · {positives} with a polyp in the report · {frames} frames":
    "{studies} مطالعه از این آرشیو · {positives} مورد با پولیپ در گزارش · {frames} فریم",
  "Recall": "حساسیت",
  "Precision": "دقت",
  "Study ROC AUC": "سطح زیر منحنی ROC (مطالعه)",
  "threshold-free": "بدون آستانه",
  "{tp} of {n} found": "{tp} از {n} یافت شد",
  "{fp} false alarms": "{fp} هشدار نادرست",
  "Show detail": "نمایش جزئیات",
  "Hide detail": "پنهان کردن جزئیات",
  "Specificity": "ویژگی",
  "NPV": "ارزش اخباری منفی",
  "Youden J": "شاخص یودن J",
  "Confusion": "ماتریس درهم‌ریختگی",
  "TP / FN / FP / TN": "مثبت درست / منفی نادرست / مثبت نادرست / منفی درست",
  "Recall against false-alarm burden": "حساسیت در برابر بار هشدارهای نادرست",
  "Confidence": "آستانه اطمینان",
  "False frames per clean study": "فریم نادرست در هر مطالعه سالم",
  "Clean studies alerted": "مطالعات سالم دارای هشدار",
  "Real-time colonoscopy polyp detection · RT-DETR (TRUE-Colon) · fewest false alarms on our own archive":
    "تشخیص بلادرنگ پولیپ در کولونوسکوپی · RT-DETR (TRUE-Colon) · کمترین هشدار کاذب در آرشیو ما",
  "YOLOv5m · 320px · border cropped": "YOLOv5m · ۳۲۰ پیکسل · با برش حاشیه",
  "YOLOv5m · 320px · no crop": "YOLOv5m · ۳۲۰ پیکسل · بدون برش",
  "YOLOv5m · 640px": "YOLOv5m · ۶۴۰ پیکسل",
  "YOLO11m · 6-dataset fine-tune": "YOLO11m · آموزش روی ۶ مجموعه‌داده",
  "YOLO11n · nano": "YOLO11n · نانو",
  "YOLO11n · nano · 320px": "YOLO11n · نانو · ۳۲۰ پیکسل",
  "RT-DETR-R18": "RT-DETR-R18",
  "Deployed. Kvasir-SEG fine-tune, run at the resolution the browser sends, with the black border cropped off first.":
    "در حال استفاده. آموزش‌دیده روی Kvasir-SEG، اجرا در همان اندازه‌ای که مرورگر می‌فرستد، با حذف حاشیه سیاه پیش از استنتاج.",
  "The same model and resolution without the crop — 13.5% of every frame is black border, and the pixel budget is spent on it.":
    "همان مدل و همان اندازه بدون برش — ۱۳٫۵٪ هر فریم حاشیه سیاه است و بودجه پیکسلی صرف آن می‌شود.",
  "The original baseline, run at 640px. Four times the compute of 320 for the same accuracy the crop recovers.":
    "خط پایه اولیه با اندازه ۶۴۰ پیکسل. چهار برابر محاسبات ۳۲۰ برای همان دقتی که برش بازیابی می‌کند.",
  "Trained on a pooled 6-dataset corpus. Best ranking of any model tried, but it ties on recall and costs more to run.":
    "آموزش‌دیده روی مجموعه‌ای از ۶ دیتاست. بهترین رتبه‌بندی میان مدل‌های آزموده‌شده، اما در حساسیت برابر است و اجرای آن گران‌تر.",
  "Nano-class model. Fast enough for anything, but it misses roughly a third of the studies.":
    "مدل رده نانو. برای هر کاری به‌اندازه کافی سریع، اما حدود یک‌سوم مطالعات را از دست می‌دهد.",
  "Nano at deployment resolution. Never wrong when it fires, and almost never fires.":
    "نانو در اندازه استقرار. وقتی هشدار می‌دهد هرگز اشتباه نمی‌کند، و تقریباً هرگز هشدار نمی‌دهد.",
  "Transformer detector, evaluated for comparison. Not competitive on this corpus.":
    "آشکارساز ترنسفورمری، صرفاً برای مقایسه ارزیابی شد. روی این مجموعه رقابتی نیست.",
  "Measured on this deployment's own archive against the endoscopist's report, not on a public benchmark. With only {positives} report-positive studies, one study is worth about {pts} points of recall — treat small differences as noise and compare on ROC AUC, which uses every study and needs no threshold.":
    "اندازه‌گیری‌شده روی آرشیو همین استقرار و در مقایسه با گزارش پزشک، نه روی یک محک عمومی. با تنها {positives} مطالعه دارای پولیپ در گزارش، هر مطالعه حدود {pts} واحد حساسیت ارزش دارد — تفاوت‌های کوچک را نویز بدانید و مقایسه را بر پایه ROC AUC انجام دهید که همه مطالعات را به کار می‌گیرد و به آستانه نیاز ندارد.",
  "Model comparison": "مقایسه مدل‌ها",
  "Measured on our own studies, against the endoscopist's report":
    "اندازه‌گیری‌شده روی مطالعات خودمان، در مقایسه با گزارش پزشک",
  "All models": "همه مدل‌ها",
  "Include noisy-frame false alarms": "احتساب هشدارهای نادرست روی فریم‌های نویزی",
  "Model": "مدل",
  "ROC AUC": "سطح زیر منحنی ROC",
  "Fires on noise": "هشدار روی نویز",
  "studies found": "مطالعات یافت‌شده",
  "of alerts, correct": "از هشدارها، درست",
  "clean studies left alone": "مطالعات سالم بدون هشدار",
  "lower is better": "کمتر بهتر است",
  "not run": "اجرا نشده",
  "Click a row for the full breakdown. Click a column heading to sort.":
    "برای دیدن جزئیات کامل روی یک سطر و برای مرتب‌سازی روی عنوان ستون کلیک کنید.",
  "Found": "یافت‌شده",
  "Missed": "از دست رفته",
  "report-positive studies": "مطالعات دارای پولیپ در گزارش",
  "false negatives": "منفی‌های نادرست",
  "of {n} clean studies": "از {n} مطالعه سالم",
  "sensitivity + specificity − 1": "حساسیت + ویژگی − ۱",
  "Sensitivity by polyp size": "حساسیت بر اساس اندازه پولیپ",
  "Sensitivity by morphology": "حساسیت بر اساس ریخت‌شناسی",
  "Noisy frames fired on": "فریم‌های نویزی دارای هشدار",
  "Compare all models →": "مقایسه همه مدل‌ها ←",
  "<=5mm": "≤ ۵ میلی‌متر",
  "6-9mm": "۶ تا ۹ میلی‌متر",
  ">=10mm": "≥ ۱۰ میلی‌متر",
  "size not stated": "اندازه ذکر نشده",
  "sessile": "پایه‌پهن (سسیل)",
  "not stated": "ذکر نشده",
  "Every row is the same evaluation: {studies} colonoscopy studies from this archive, scored against the endoscopist's report. A study counts as a detection when the model fires on at least 3 frames at confidence 0.70 or above. {positives} of the studies have a polyp in the report; {negatives} do not.":
    "هر سطر همان ارزیابی یکسان است: {studies} مطالعه کولونوسکوپی از این آرشیو، سنجیده‌شده در برابر گزارش پزشک. یک مطالعه زمانی «شناسایی‌شده» شمرده می‌شود که مدل دست‌کم روی ۳ فریم با اطمینان ۰٫۷۰ یا بیشتر هشدار دهد. {positives} مطالعه در گزارش پولیپ دارند و {negatives} مطالعه ندارند.",
  "Published benchmark scores are not shown. A model trained on Kvasir reports its accuracy on Kvasir, which says little about this hospital's footage — the deployed model scores mAP50 0.93 there and finds {recall}% of studies here.":
    "امتیازهای محک‌های منتشرشده نمایش داده نمی‌شوند. مدلی که روی Kvasir آموزش دیده دقتش را روی همان Kvasir گزارش می‌کند و این چیز زیادی درباره تصاویر این بیمارستان نمی‌گوید — مدل مستقرشده آنجا mAP50 برابر ۰٫۹۳ می‌گیرد و اینجا {recall}٪ مطالعات را می‌یابد.",
  "\"Fires on noise\" is a separate frame-level test: {frames} frames the review panel marked noisy and never called a polyp, so their true label is no-polyp and every detection is wrong by construction. It is kept apart from the study numbers because a study needs 3 frames to be called positive — one stray box costs no study, but it does cost attention. These panel frames arrive already tightly cropped, so the border crop is a no-op on this set and cannot be judged by it.":
    "«هشدار روی نویز» یک آزمون جداگانه در سطح فریم است: {frames} فریم که پنل بازبینی آن‌ها را نویزی علامت زده و هرگز پولیپ ندانسته است، پس برچسب واقعی‌شان «بدون پولیپ» است و هر شناسایی روی آن‌ها ذاتاً نادرست است. این آزمون جدا از اعداد سطح‌مطالعه نگه داشته شده، چون یک مطالعه برای مثبت شمرده‌شدن به ۳ فریم نیاز دارد — یک کادر پرت هزینه‌ای در سطح مطالعه ندارد، اما توجه پزشک را هدر می‌دهد. این فریم‌های پنل از پیش کاملاً برش خورده‌اند، بنابراین برش حاشیه روی این مجموعه بی‌اثر است و با آن نمی‌توان قضاوتش کرد.",
  "Measured on {frames} frames across {studies} studies. With only {positives} report-positive studies, one study is worth about {pts} points of recall — treat small differences as noise, and compare models on ROC AUC, which uses every study and needs no threshold.":
    "اندازه‌گیری‌شده روی {frames} فریم در {studies} مطالعه. با تنها {positives} مطالعه دارای پولیپ در گزارش، هر مطالعه حدود {pts} واحد حساسیت ارزش دارد — تفاوت‌های کوچک را نویز بدانید و مقایسه مدل‌ها را بر پایه ROC AUC انجام دهید که همه مطالعات را به کار می‌گیرد و به آستانه نیاز ندارد.",
  "Settings": "تنظیمات",
  "Input size": "اندازه ورودی",
  "Border crop": "برش حاشیه",
  "on": "روشن",
  "off": "خاموش",
  "Variant": "پیکربندی",
  "best backend": "بهترین بک‌اند",
  "not benchmarked": "سنجش نشده",
  "not swept at this point": "در این نقطه سنجیده نشده",
  "Breakdown": "تفکیک",
  "clean left alone": "سالم‌های بدون هشدار",
  "this is what runs today": "این همان چیزی است که امروز اجرا می‌شود",
  "Only detections at or above this score count.":
    "فقط شناسایی‌هایی که امتیازشان از این حد کمتر نباشد شمرده می‌شوند.",
  "Frames to call a study positive": "تعداد فریم لازم برای مثبت شمردن یک مطالعه",
  "A lone flagged frame is usually noise; several is a finding.":
    "یک فریم تنها معمولاً نویز است؛ چند فریم یعنی یک یافته.",
  "Reset to what is deployed (0.70, 3 frames)":
    "بازنشانی به مقادیر مستقرشده (۰٫۷۰ و ۳ فریم)",
  "All variants at confidence {conf} and {n} frames":
    "همه پیکربندی‌ها با آستانه {conf} و {n} فریم",
  "Only one crop setting was measured for this combination — the greyed option was never run, and is not estimated here.":
    "برای این ترکیب فقط یک حالت برش اندازه‌گیری شده است — گزینه خاکستری هرگز اجرا نشده و اینجا تخمین زده نمی‌شود.",
  "Click a row to select it. Click a column heading to sort. Deltas are against the deployed variant at the same operating point.":
    "برای انتخاب روی یک سطر و برای مرتب‌سازی روی عنوان ستون کلیک کنید. اختلاف‌ها نسبت به پیکربندی مستقرشده در همان نقطه کاری محاسبه می‌شوند.",
  "This combination was not swept at that operating point.":
    "این ترکیب در آن نقطه کاری سنجیده نشده است.",
  "Speed was not benchmarked for this input size.":
    "سرعت برای این اندازه ورودی سنجیده نشده است.",
  "{fps} fps · p90 {p90} ms": "{fps} فریم بر ثانیه · صدک ۹۰: {p90} میلی‌ثانیه",
  "Measured on the development laptop, one frame at a time. The deployed server is a different machine and slower — quote its own logs, not these, for what a clinic will see.":
    "اندازه‌گیری‌شده روی لپ‌تاپ توسعه، هر بار یک فریم. سرور مستقرشده ماشین دیگری است و کندتر — برای آنچه در کلینیک دیده می‌شود به لاگ‌های خودِ سرور استناد کنید، نه به این اعداد.",
  "Fires on {pct}% of the {frames} reviewer-labelled noisy frames at this threshold — every one of those is a false alarm.":
    "در این آستانه روی {pct}٪ از {frames} فریم نویزیِ برچسب‌خورده توسط بازبین هشدار می‌دهد — هر کدام یک هشدار نادرست است.",
  "These two breakdowns are computed at the deployed operating point (0.70, 3 frames) and do not follow the sliders.":
    "این دو تفکیک در نقطه کاری مستقرشده (۰٫۷۰ و ۳ فریم) محاسبه شده‌اند و از لغزنده‌ها پیروی نمی‌کنند.",
  "Every row is the same evaluation: {studies} colonoscopy studies from this archive, scored against the endoscopist's report. {positives} have a polyp in the report; {negatives} do not.":
    "هر سطر همان ارزیابی یکسان است: {studies} مطالعه کولونوسکوپی از این آرشیو، سنجیده‌شده در برابر گزارش پزشک. {positives} مطالعه در گزارش پولیپ دارند و {negatives} مطالعه ندارند.",
  "Deployed. Kvasir-SEG fine-tune at the resolution the browser sends, with the black border cropped off first.":
    "مستقرشده. آموزش‌دیده روی Kvasir-SEG در همان اندازه‌ای که مرورگر می‌فرستد، با حذف حاشیه سیاه پیش از استنتاج.",
  "The original baseline at 640px. Four times the compute of 320 for the accuracy the crop recovers at 320.":
    "خط پایه اولیه با ۶۴۰ پیکسل. چهار برابر محاسبات ۳۲۰ برای همان دقتی که برش در ۳۲۰ بازیابی می‌کند.",
  "The 6-dataset fine-tune at deployment resolution, uncropped.":
    "مدل آموزش‌دیده روی ۶ دیتاست، در اندازه استقرار، بدون برش.",
  "The 6-dataset fine-tune at deployment resolution, cropped — the combination never previously measured.":
    "مدل آموزش‌دیده روی ۶ دیتاست، در اندازه استقرار، با برش — ترکیبی که پیش‌تر هرگز اندازه‌گیری نشده بود.",
  "Trained on a pooled 6-dataset corpus. Best ranking of anything tried, and by far the quietest on noise.":
    "آموزش‌دیده روی مجموعه‌ای از ۶ دیتاست. بهترین رتبه‌بندی میان همه موارد آزموده‌شده و به‌مراتب کم‌هشدارترین روی نویز.",
  // --- Recording quality selector (RecordingControls) ---
  "Recording quality": "کیفیت ضبط",
  "Standard — ~{mb} MB/min": "معمولی — حدود {mb} مگابایت در دقیقه",
  "High — ~{mb} MB/min": "بالا — حدود {mb} مگابایت در دقیقه",
  "Maximum — ~{mb} MB/min": "حداکثر — حدود {mb} مگابایت در دقیقه",
  "Quality changes take effect when the next recording starts.": "تغییر کیفیت از شروع ضبط بعدی اعمال می‌شود.",

  // --- Recording bitrate slider ---
  "{mbps} Mbps · ~{mb} MB/min": "{mbps} مگابیت بر ثانیه · حدود {mb} مگابایت در دقیقه",
  "1.2 = the old setting · 8 = the clinic's own still-image quality · above 12 mostly stores noise.": "۱٫۲ = تنظیم قبلی · ۸ = کیفیت تصاویر ثابت خود کلینیک · بالاتر از ۱۲ بیشتر نویز ذخیره می‌کند.",

  // --- Out-of-body wait slider (RecordingControls) ---
  "Out-of-body wait before treating it as a new patient": "زمان انتظار خارج از بدن قبل از شمارش به‌عنوان بیمار جدید",
  "{min} min": "{min} دقیقه",
  "{s}s": "{s} ثانیه",
  "Nothing uploads during a short out-of-body gap -- the recording just waits. Past this many seconds, it stops, uploads, and the next re-entry starts a new recording.":
    "در یک وقفه کوتاه خارج از بدن چیزی بارگذاری نمی‌شود — ضبط فقط منتظر می‌ماند. پس از این مدت، ضبط متوقف، بارگذاری و با ورود بعدی، ضبط تازه‌ای آغاز می‌شود.",

  // --- Live picture controls (enhancement + proc-amp) ---
  "Picture settings": "تنظیمات تصویر",
  " · enhancement on": " · بهبود روشن",
  "Deinterlace": "اصلاح درهم‌بافی",
  "Deinterlace: checking signal…": "اصلاح درهم‌بافی: بررسی سیگنال…",
  "Deinterlace: off — progressive signal": "اصلاح درهم‌بافی: خاموش — سیگنال غیر درهم‌بافته",
  "Deinterlace: off": "اصلاح درهم‌بافی: خاموش",
  "Deinterlace: on · {ms} ms/frame": "اصلاح درهم‌بافی: روشن · {ms} میلی‌ثانیه در هر فریم",
  "This signal is progressive — deinterlacing is unnecessary and is not running, whatever is selected above.": "این سیگنال درهم‌بافته نیست — اصلاح درهم‌بافی لازم نیست و اجرا نمی‌شود، هرچه در بالا انتخاب شده باشد.",
  "Off — showing the signal as the card sends it.": "خاموش — سیگنال همان‌طور که از کارت می‌رسد نشان داده می‌شود.",
  "Running now, costing ~{ms} ms of every frame.": "هم‌اکنون در حال اجراست و حدود {ms} میلی‌ثانیه از هر فریم را می‌گیرد.",
  "Automatic (motion-adaptive)": "خودکار (تطبیقی با حرکت)",
  "Bob (discard a field)": "باب (حذف یک فیلد)",
  "Off (show the raw signal)": "خاموش (نمایش سیگنال خام)",
  "Denoise": "کاهش نویز",
  "Sharpen": "وضوح لبه‌ها",
  "Correct to 4:3 (SD pixels are not square)": "اصلاح نسبت به ۴:۳ (پیکسل‌های SD مربعی نیستند)",
  "From the capture card itself — these change the signal every part of the app receives.": "از خودِ کارت تصویربرداری — این‌ها سیگنالی را که همه بخش‌های برنامه دریافت می‌کنند تغییر می‌دهند.",
  "Picture settings change what you see, not what is analysed or recorded.": "تنظیمات تصویر فقط آنچه می‌بینید را تغییر می‌دهد، نه آنچه تحلیل یا ضبط می‌شود.",
  "brightness": "روشنایی",
  "contrast": "کنتراست",
  "saturation": "اشباع رنگ",
  "sharpness": "تیزی",

  // --- Engineering tools row (home page) ---
  "Tools": "ابزارها",
  "🩺 Capture-card diagnostic": "🩺 عیب‌یابی کارت تصویربرداری",
  "🎛 Capture simulator": "🎛 شبیه‌ساز کارت تصویربرداری",

  // --- Tool cards (home page) ---
  "Measure this computer & capture card": "سنجش این رایانه و کارت تصویربرداری",
  "Runs a 2-minute test and files the result. Needs the card plugged in.": "یک آزمون دو دقیقه‌ای اجرا و نتیجه را بایگانی می‌کند. کارت باید متصل باشد.",
  "Tune picture & recording quality": "تنظیم کیفیت تصویر و ضبط",
  "Replays a saved video or the live card to compare settings side by side.": "یک ویدیوی ذخیره‌شده یا تصویر زندهٔ کارت را پخش می‌کند تا تنظیم‌ها را کنار هم مقایسه کنید.",

  // --- Deinterlacer menu + enhancement watchdog ---
  "Motion-adaptive (default)": "تطبیقی با حرکت (پیش‌فرض)",
  "Bwdif-style (best quality)": "سبک Bwdif (بهترین کیفیت)",
  "Yadif-style": "سبک Yadif",
  "Blend fields": "ترکیب دو فیلد",
  "Off (raw signal)": "خاموش (سیگنال خام)",
  "Turn enhancement off": "خاموش کردن بهبود تصویر",
  "Enhancement switched off — it was too slow on this computer.": "بهبود تصویر خاموش شد — روی این رایانه بیش از حد کند بود.",

  // --- Proc-amp auto-tune ---
  "Auto-tune": "تنظیم خودکار",
  "Tuning the capture card…": "در حال تنظیم کارت تصویربرداری…",
  "Tuned automatically when the card is connected. Adjust only if you want to.": "هنگام اتصال کارت به‌طور خودکار تنظیم می‌شود. فقط در صورت تمایل تغییر دهید.",

  "Motion-adaptive (original)": "تطبیقی با حرکت (نسخهٔ اولیه)",

  // --- Calibrating step (before live camera starts) ---
  "🎛 Calibrating — tuning the picture and finding the frame": "🎛 کالیبراسیون — تنظیم تصویر و یافتن قاب تصویر",
  "This runs once, before anything is sent to the AI, so the live session starts at full speed.":
    "این فقط یک‌بار و پیش از ارسال هر چیزی به هوش مصنوعی انجام می‌شود، تا جلسهٔ زنده با سرعت کامل شروع شود.",
  "Tuning the picture": "تنظیم تصویر",
  "Finding the frame": "یافتن قاب تصویر",
  "{pct}% border found": "٪{pct} حاشیه یافت شد",
  "Checking AI speed": "بررسی سرعت هوش مصنوعی",
  "↻ Redo auto-tune": "↻ تکرار تنظیم خودکار",
  "↻ Redo framing": "↻ تکرار یافتن قاب تصویر",
  "Adjust crop manually": "تنظیم دستی ناحیهٔ برش",
  "↻ Re-check AI speed": "↻ بررسی دوبارهٔ سرعت هوش مصنوعی",
  "Waiting for calibration to finish…": "در انتظار پایان کالیبراسیون…",
  "▶ Start now ({n})": "▶ شروع همین حالا ({n})",
  "▶ Start now": "▶ شروع همین حالا",
  "Starting on its own in {n}s — click Start now to go immediately.":
    "تا {n} ثانیهٔ دیگر به‌طور خودکار شروع می‌شود — برای شروع فوری روی «شروع همین حالا» کلیک کنید.",

  // --- The review timeline: a spot per captured frame, and playing from one ---
  "Click to play from that moment": "برای پخش از آن لحظه کلیک کنید",
  "{at} · {conf}%": "{at} · {conf}٪",
  "▶ Play from here": "▶ پخش از اینجا",
  "Play from a few seconds before this frame, forward to now": "از چند ثانیه پیش از این فریم تا همین حالا پخش می‌کند",
  "Latest detection": "آخرین تشخیص",
  "No video is held for that moment — only the captured frame.": "برای آن لحظه ویدیویی نگه داشته نشده — فقط فریم ثبت‌شده.",
  "One frame back": "یک فریم به عقب",
  "One frame forward": "یک فریم به جلو",
  "← Back to the captured frame": "← بازگشت به فریم ثبت‌شده",
  "Caught up to the live view.": "به نمای زنده رسید.",
  "Following the live view": "در حال دنبال کردن نمای زنده",
  "· live": "· زنده",

  // --- WebRTC mode: server-side recording (LiveCameraPlayer) ---
  "(recorded on the server)": "(روی سرور ضبط می‌شود)",
  "Not recording": "در حال ضبط نیست",
  "Not recording -- starts when the scope is inside the body": "در حال ضبط نیست — وقتی آندوسکوپ وارد بدن شود شروع می‌شود",
  "Starting recording...": "در حال شروع ضبط...",
  "Recording on server · {time}": "در حال ضبط روی سرور · {time}",
  "Recording paused (scope outside the body) · {time}": "ضبط متوقف موقت (آندوسکوپ بیرون از بدن) · {time}",
  "Recording failed: {error}": "ضبط ناموفق بود: {error}",
  "Picture size sent over WebRTC -- also the size of the saved video and captures. Bigger is sharper but uses more of the clinic's upload. Pick before starting.":
    "اندازهٔ تصویری که با WebRTC فرستاده می‌شود — اندازهٔ ویدیوی ذخیره‌شده و تصاویر ثبت‌شده هم همین است. بزرگ‌تر واضح‌تر است ولی پهنای باند آپلود کلینیک را بیشتر مصرف می‌کند. پیش از شروع انتخاب کنید.",
  "{w}px (default)": "{w} پیکسل (پیش‌فرض)",
  "Native size (default)": "اندازهٔ اصلی (پیش‌فرض)",
  "{w}px": "{w} پیکسل",
  "Experimental: sends video via WebRTC instead of per-frame JPEG. The server records the video and files captures itself. Pick before starting.":
    "آزمایشی: ویدیو را به‌جای فریم‌به‌فریم JPEG از طریق WebRTC می‌فرستد. سرور خودش ویدیو را ضبط و تصاویر را ثبت می‌کند. پیش از شروع انتخاب کنید.",


  // --- Clinic hours page (/schedule) ---
  "Clinic hours": "ساعات کار در کلینیک",
  "Weekly routine": "برنامهٔ ثابت هفتگی",
  "Your usual hours, repeated every week.": "ساعات معمول شما که هر هفته تکرار می‌شود.",
  "Day by day": "روز به روز",
  "Pick any dates, past ones too. Change a single day, or tick the box to see only the days you changed.":
    "هر بازهٔ زمانی، حتی گذشته، را انتخاب کنید. یک روز را تغییر دهید، یا با تیک زدن، فقط روزهای تغییریافته را ببینید.",
  "Previous week": "هفتهٔ قبل",
  "Next week": "هفتهٔ بعد",
  "From": "از",
  "To": "تا",
  "Only changed days": "فقط روزهای تغییریافته",
  "No changes in this period.": "در این بازه تغییری ثبت نشده است.",
  "The end date is before the start date.": "تاریخ پایان قبل از تاریخ شروع است.",
  "Pick a shorter range (up to 400 days).": "بازهٔ کوتاه‌تری انتخاب کنید (حداکثر ۴۰۰ روز).",
  "+ Add hours": "+ افزودن ساعت",
  "Save routine": "ذخیرهٔ برنامهٔ ثابت",
  "Save this day": "ذخیرهٔ این روز",
  "Not in clinic": "در کلینیک نیستم",
  "Not in clinic this day": "این روز در کلینیک نیستم",
  "Back to routine": "بازگشت به برنامهٔ ثابت",
  "Note (optional)": "یادداشت (اختیاری)",
  "Changed": "تغییر یافته",
  "Saved": "ذخیره شد",
  "Monday": "دوشنبه", "Tuesday": "سه‌شنبه", "Wednesday": "چهارشنبه", "Thursday": "پنجشنبه",
  "Friday": "جمعه", "Saturday": "شنبه", "Sunday": "یکشنبه",
  "Back": "بازگشت",
  "Edit": "ویرایش",
  "This week": "این هفته",

};
