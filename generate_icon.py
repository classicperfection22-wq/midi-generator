"""
Professional Icon Generator for MIDI Generator
Creates a desktop icon with music/MIDI theme
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import os

def create_midi_icon(output_path="icon.ico", size=256):
    """
    Generate a professional MIDI Generator icon with musical notes and color theme.
    
    Args:
        output_path: Where to save the .ico file
        size: Icon size in pixels (will be resized for ico format)
    """
    
    # Create a new image with dark background (matching app theme)
    img = Image.new('RGBA', (size, size), color=(30, 30, 40, 255))
    draw = ImageDraw.Draw(img)
    
    # Define colors
    ACCENT_BLUE = (100, 180, 255)
    ACCENT_GREEN = (120, 220, 150)
    DARK_BG = (30, 30, 40)
    TEXT_BRIGHT = (240, 240, 240)
    
    # Draw gradient-like background (darker to slightly lighter)
    for y in range(size):
        # Subtle gradient
        alpha = int(30 + (y / size) * 15)
        color = tuple(list((40, 40, 55))[:3])
        draw.rectangle([(0, y), (size, y+1)], fill=color)
    
    # Draw large musical notes (main visual element)
    # Note: Musical note style elements
    
    # Draw circle as base (represents note head)
    circle_center_x = size // 3
    circle_center_y = size // 2.5
    circle_radius = size // 6
    
    # First note
    draw.ellipse(
        [(circle_center_x - circle_radius, circle_center_y - circle_radius),
         (circle_center_x + circle_radius, circle_center_y + circle_radius)],
        fill=ACCENT_BLUE, outline=ACCENT_BLUE
    )
    
    # Stem for first note
    stem_x = circle_center_x + circle_radius
    draw.rectangle(
        [(stem_x, circle_center_y - circle_radius - size // 4),
         (stem_x + size // 20, circle_center_y)],
        fill=ACCENT_BLUE
    )
    
    # Second note (slightly offset)
    circle_center_x2 = size * 0.65
    circle_center_y2 = size // 2
    
    draw.ellipse(
        [(circle_center_x2 - circle_radius, circle_center_y2 - circle_radius),
         (circle_center_x2 + circle_radius, circle_center_y2 + circle_radius)],
        fill=ACCENT_GREEN, outline=ACCENT_GREEN
    )
    
    # Stem for second note
    stem_x2 = circle_center_x2 + circle_radius
    draw.rectangle(
        [(stem_x2, circle_center_y2 - circle_radius - size // 3.5),
         (stem_x2 + size // 20, circle_center_y2)],
        fill=ACCENT_GREEN
    )
    
    # Draw connecting beam (like in sheet music)
    beam_y_start = circle_center_y - circle_radius - size // 4
    beam_y_end = circle_center_y2 - circle_radius - size // 3.5
    draw.polygon(
        [(stem_x, beam_y_start),
         (stem_x2, beam_y_end),
         (stem_x2 + size // 15, beam_y_end + size // 20),
         (stem_x + size // 15, beam_y_start + size // 20)],
        fill=ACCENT_BLUE
    )
    
    # Add subtle "M" for MIDI Generator
    try:
        # Try to use a system font, fallback to default
        font_size = int(size // 3.5)
        # Create text at bottom
        text = "M"
        # Get text bounding box to center it
        draw.text(
            (size - font_size * 1.2, size - font_size - 10),
            text,
            fill=TEXT_BRIGHT,
            font=None  # Use default font
        )
    except:
        pass
    
    # Draw border accent
    border_width = 2
    draw.rectangle(
        [(border_width, border_width), (size - border_width, size - border_width)],
        outline=ACCENT_GREEN,
        width=border_width
    )
    
    # Save as .ico with multiple sizes for compatibility
    # Create resized versions for different sizes
    sizes = [16, 32, 64, 128, 256]
    ico_images = []
    
    for icon_size in sizes:
        resized = img.resize((icon_size, icon_size), Image.Resampling.LANCZOS)
        ico_images.append(resized)
    
    # Save as .ico format
    ico_images[0].save(
        output_path,
        format='ICO',
        sizes=[(icon_size, icon_size) for icon_size in sizes]
    )
    
    print(f"✓ Icon created: {output_path}")
    print(f"  Sizes: {', '.join([f'{s}x{s}' for s in sizes])}")
    print(f"  File size: {os.path.getsize(output_path) / 1024:.1f} KB")
    
    return output_path


def create_desktop_shortcut(exe_path, install_dir="C:\\Program Files\\MIDI Generator"):
    """
    Create a desktop shortcut to MIDI Generator.
    (Note: This requires Windows + pywin32, alternative included below)
    """
    try:
        import win32com.client
        
        # Create shortcut
        shell = win32com.client.Dispatch("WScript.Shell")
        desktop = shell.SpecialFolders("Desktop")
        shortcut_path = os.path.join(desktop, "MIDI Generator.lnk")
        
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = exe_path
        shortcut.WorkingDirectory = install_dir
        shortcut.IconLocation = os.path.join(install_dir, "icon.ico")
        shortcut.save()
        
        print(f"✓ Desktop shortcut created: {shortcut_path}")
        return shortcut_path
    except ImportError:
        print("Note: pywin32 not installed. Shortcut creation skipped.")
        print("Shortcut will be created automatically by installer.")
        return None


if __name__ == "__main__":
    script_dir = Path(__file__).parent
    icon_path = script_dir / "icon.ico"
    
    print("=" * 60)
    print("MIDI GENERATOR - Icon Creator")
    print("=" * 60)
    print()
    
    # Create icon
    create_midi_icon(str(icon_path))
    
    print()
    print("Icon successfully created!")
    print(f"Location: {icon_path}")
    print()
    print("This icon will be used for:")
    print("  • The .exe file icon")
    print("  • Start Menu shortcuts")
    print("  • Desktop shortcuts")
    print("  • Application window")
    print()
