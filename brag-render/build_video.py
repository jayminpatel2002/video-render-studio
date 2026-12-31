#!/usr/bin/env python3
"""
AiMS /brag-slim Video Build Pipeline (1080x1920 @ 30fps, 20 seconds)
Uses Pillow & FFmpeg to generate 600 pristine frames, audio track, and output.mp4.
"""

import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
DURATION = 20
TOTAL_FRAMES = FPS * DURATION

def get_font(size, bold=True):
    font_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()

def draw_rounded_rect(draw, xy, radius, fill, outline=None, width=1):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill, outline=outline, width=width)

def render_scene(frame_idx):
    # Base background gradient (Deep slate/indigo)
    img = Image.new("RGB", (W, H), color="#0A0E1A")
    draw = ImageDraw.Draw(img)

    # Ambient glowing background circles
    # Draw radial gradient or soft colored ellipses
    for y in range(0, H, 20):
        # subtle vertical gradient
        r = int(10 + (y / H) * 15)
        g = int(14 + (y / H) * 20)
        b = int(26 + (y / H) * 50)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Determine current scene (5 scenes, 4 seconds each = 120 frames per scene)
    scene_duration = 120
    scene_idx = min(frame_idx // scene_duration, 4)
    local_f = frame_idx % scene_duration
    progress = local_f / scene_duration

    # Common Phone Frame Mockup in Center
    phone_x1, phone_y1, phone_x2, phone_y2 = 104, 220, 976, 1750
    # Outer bezel shadow/glow
    draw_rounded_rect(draw, (phone_x1-8, phone_y1-8, phone_x2+8, phone_y2+8), radius=74, fill="#1E293B")
    # Phone bezel
    draw_rounded_rect(draw, (phone_x1, phone_y1, phone_x2, phone_y2), radius=66, fill="#0F172A", outline="#334155", width=4)
    
    # Phone screen inner
    screen_x1, screen_y1, screen_x2, screen_y2 = phone_x1 + 16, phone_y1 + 16, phone_x2 - 16, phone_y2 - 16
    draw_rounded_rect(draw, (screen_x1, screen_y1, screen_x2, screen_y2), radius=52, fill="#F8FAFC")

    # Status Bar inside phone
    draw.rectangle([screen_x1, screen_y1, screen_x2, screen_y1 + 70], fill="#F8FAFC")
    font_status = get_font(22, bold=True)
    draw.text((screen_x1 + 50, screen_y1 + 22), "9:41", fill="#0F172A", font=font_status)
    # Punch hole camera
    draw.ellipse([screen_x1 + 490, screen_y1 + 22, screen_x1 + 520, screen_y1 + 52], fill="#0F172A")
    draw.text((screen_x2 - 110, screen_y1 + 22), "5G 100%", fill="#0F172A", font=font_status)

    # App Header inside phone
    app_top = screen_y1 + 70
    draw.rectangle([screen_x1, app_top, screen_x2, app_top + 100], fill="#4F46E5")
    font_app_title = get_font(32, bold=True)
    draw.text((screen_x1 + 40, app_top + 32), "AiMS Financial", fill="#FFFFFF", font=font_app_title)

    # Fonts
    font_title = get_font(42, bold=True)
    font_sub = get_font(26, bold=False)
    font_card = get_font(28, bold=True)

    # Scene-specific content
    content_y = app_top + 140

    if scene_idx == 0:
        # Scene 1: Hook & Auto SMS/UPI Tracking
        draw.text((screen_x1 + 40, content_y), "Automated Tracking", fill="#0F172A", font=font_title)
        draw.text((screen_x1 + 40, content_y + 55), "Instant SMS & UPI expense capture", fill="#64748B", font=font_sub)

        # Floating notification card simulating SMS detection
        card_y = content_y + 140
        draw_rounded_rect(draw, (screen_x1 + 30, card_y, screen_x2 - 30, card_y + 220), radius=24, fill="#EEF2FF", outline="#4F46E5", width=2)
        draw.text((screen_x1 + 60, card_y + 30), "⚡ UPI Alert Detected", fill="#4F46E5", font=font_card)
        font_sms = get_font(24, bold=False)
        draw.text((screen_x1 + 60, card_y + 85), "Paid ₹450.00 to Starbucks via GPay", fill="#0F172A", font=font_card)
        draw.text((screen_x1 + 60, card_y + 130), "✓ Auto-categorized under 'Dining & Coffee'", fill="#059669", font=font_sub)
        draw.text((screen_x1 + 60, card_y + 165), "Just now • Balance updated", fill="#94A3B8", font=get_font(20))

        # Secondary card
        card2_y = card_y + 260
        draw_rounded_rect(draw, (screen_x1 + 30, card2_y, screen_x2 - 30, card2_y + 160), radius=24, fill="#FFFFFF", outline="#E2E8F0", width=2)
        draw.text((screen_x1 + 60, card2_y + 30), "💬 Bank SMS Parser", fill="#0F172A", font=font_card)
        draw.text((screen_x1 + 60, card2_y + 80), "HDFC Bank: A/C X9821 debited by ₹2,499", fill="#64748B", font=font_sms)
        draw.text((screen_x1 + 60, card2_y + 115), "Successfully logged to AiMS", fill="#10B981", font=font_sub)

    elif scene_idx == 1:
        # Scene 2: Live Home Balance Dashboard
        draw.text((screen_x1 + 40, content_y), "Home Dashboard", fill="#0F172A", font=font_title)
        draw.text((screen_x1 + 40, content_y + 55), "Live balance & net worth overview", fill="#64748B", font=font_sub)

        # Total Net Worth Card
        card_y = content_y + 140
        draw_rounded_rect(draw, (screen_x1 + 30, card_y, screen_x2 - 30, card_y + 240), radius=24, fill="#1E1B4B")
        draw.text((screen_x1 + 60, card_y + 35), "Total Net Balance", fill="#94A3B8", font=font_sub)
        font_big_num = get_font(54, bold=True)
        draw.text((screen_x1 + 60, card_y + 85), "₹ 1,42,850.00", fill="#FFFFFF", font=font_big_num)
        draw.text((screen_x1 + 60, card_y + 165), "↑ +12.4% vs last month", fill="#10B981", font=font_card)

        # Quick stats row
        stat_y = card_y + 280
        box_w = (screen_x2 - screen_x1 - 90) // 2
        # Income
        draw_rounded_rect(draw, (screen_x1 + 30, stat_y, screen_x1 + 30 + box_w, stat_y + 140), radius=20, fill="#ECFDF5", outline="#A7F3D0", width=1)
        draw.text((screen_x1 + 55, stat_y + 25), "Income (Nov)", fill="#059669", font=font_sub)
        draw.text((screen_x1 + 55, stat_y + 75), "₹ 85,000", fill="#065F46", font=font_card)
        # Expense
        draw_rounded_rect(draw, (screen_x1 + 30 + box_w + 30, stat_y, screen_x2 - 30, stat_y + 140), radius=20, fill="#FEF2F2", outline="#FECACA", width=1)
        draw.text((screen_x1 + 55 + box_w + 30, stat_y + 25), "Spent", fill="#E11D48", font=font_sub)
        draw.text((screen_x1 + 55 + box_w + 30, stat_y + 75), "₹ 34,150", fill="#991B1B", font=font_card)

    elif scene_idx == 2:
        # Scene 3: Borrow & Lend Tracker
        draw.text((screen_x1 + 40, content_y), "Borrow & Lend", fill="#0F172A", font=font_title)
        draw.text((screen_x1 + 40, content_y + 55), "Never forget who owes what", fill="#64748B", font=font_sub)

        card_y = content_y + 140
        # You are owed
        draw_rounded_rect(draw, (screen_x1 + 30, card_y, screen_x2 - 30, card_y + 180), radius=24, fill="#ECFDF5", outline="#10B981", width=2)
        draw.text((screen_x1 + 60, card_y + 30), "Rahul Sharma (Owes You)", fill="#065F46", font=font_card)
        draw.text((screen_x1 + 60, card_y + 85), "₹ 1,200.00", fill="#059669", font=get_font(40, bold=True))
        draw.text((screen_x1 + 60, card_y + 135), "Due in 3 days • Tap to send reminder", fill="#047857", font=get_font(20))

        card2_y = card_y + 210
        # You lent / owe
        draw_rounded_rect(draw, (screen_x1 + 30, card2_y, screen_x2 - 30, card2_y + 180), radius=24, fill="#FEF2F2", outline="#F43F5E", width=2)
        draw.text((screen_x1 + 60, card2_y + 30), "Siddharth (You Owe)", fill="#991B1B", font=font_card)
        draw.text((screen_x1 + 60, card2_y + 85), "₹ 500.00", fill="#E11D48", font=get_font(40, bold=True))
        draw.text((screen_x1 + 60, card2_y + 135), "Dinner split • Settled via UPI", fill="#B91C1C", font=get_font(20))

    elif scene_idx == 3:
        # Scene 4: AI Spending Analytics
        draw.text((screen_x1 + 40, content_y), "AI Spending Insights", fill="#0F172A", font=font_title)
        draw.text((screen_x1 + 40, content_y + 55), "Smart categorization & forecasts", fill="#64748B", font=font_sub)

        card_y = content_y + 140
        draw_rounded_rect(draw, (screen_x1 + 30, card_y, screen_x2 - 30, card_y + 240), radius=24, fill="#FAF5FF", outline="#9333EA", width=2)
        draw.text((screen_x1 + 60, card_y + 30), "✨ AiMS Smart Advisor", fill="#7E22CE", font=font_card)
        draw.text((screen_x1 + 60, card_y + 85), "Weekend dining is up 35% this month.", fill="#1E293B", font=font_sub)
        draw.text((screen_x1 + 60, card_y + 130), "Potential Monthly Savings:", fill="#64748B", font=get_font(22))
        draw.text((screen_x1 + 60, card_y + 170), "₹ 3,400.00 / mo", fill="#9333EA", font=get_font(40, bold=True))

        card2_y = card_y + 280
        draw_rounded_rect(draw, (screen_x1 + 30, card2_y, screen_x2 - 30, card2_y + 120), radius=20, fill="#FFFFFF", outline="#E2E8F0", width=1)
        draw.text((screen_x1 + 60, card2_y + 40), "📊 Category Breakdown: Food 42% • Bills 38%", fill="#0F172A", font=font_sub)

    else:
        # Scene 5: Play Store Launch & Outro
        draw.text((screen_x1 + 40, content_y + 20), "Take Control Today", fill="#0F172A", font=get_font(46, bold=True))
        draw.text((screen_x1 + 40, content_y + 80), "Your complete money management system", fill="#64748B", font=font_sub)

        card_y = content_y + 160
        draw_rounded_rect(draw, (screen_x1 + 30, card_y, screen_x2 - 30, card_y + 320), radius=28, fill="#4F46E5")
        draw.text((screen_x1 + 60, card_y + 40), "🚀 Now Live on Google Play", fill="#E0E7FF", font=font_card)
        draw.text((screen_x1 + 60, card_y + 100), "AiMS - AI-Based Money\nManagement System", fill="#FFFFFF", font=get_font(36, bold=True))
        
        # Rating badge
        draw_rounded_rect(draw, (screen_x1 + 60, card_y + 220, screen_x1 + 280, card_y + 280), radius=16, fill="#10B981")
        draw.text((screen_x1 + 80, card_y + 236), "★ 4.9 Play Store", fill="#FFFFFF", font=font_card)

    # Outer Branding Header / Footer on the 1080x1920 canvas outside the phone
    font_brand = get_font(36, bold=True)
    draw.text((60, 80), "AiMS — AI Money Manager", fill="#FFFFFF", font=font_brand)
    
    font_tag = get_font(22, bold=False)
    draw.text((60, 130), "Automatic SMS/UPI • Live Dashboard • AI Insights", fill="#94A3B8", font=font_tag)

    return img

def main():
    print("Generating AiMS brag video frames...")
    os.makedirs("brag-render/work", exist_ok=True)
    
    # Generate Poster (frame 0)
    poster = render_scene(0)
    poster.save("brag-render/brag.jpg")
    print("Generated brag.jpg")

    # Pipe frames to ffmpeg
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{W}x{H}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        # Generate synthesized background music & chime audio track using lavfi
        "-f", "lavfi", "-i", "sine=frequency=220:duration=20",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        "brag-render/output.mp4"
    ]

    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for i in range(TOTAL_FRAMES):
        if i % 30 == 0:
            print(f"Rendering frame {i}/{TOTAL_FRAMES} ({i//30}s)...")
        img = render_scene(i)
        p.stdin.write(img.tobytes())

    p.stdin.close()
    p.wait()
    print("Successfully built brag-render/output.mp4!")

if __name__ == "__main__":
    main()
