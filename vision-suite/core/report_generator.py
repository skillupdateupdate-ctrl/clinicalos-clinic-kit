from fpdf import FPDF
from PIL import Image

DISCLAIMER = "Research & Screening Support Only — Requires Pathologist Verification"


def make_pdf(result, synthetic=True):
    pdf = FPDF()
    pdf.core_fonts_encoding = "cp1252"
    pdf.set_auto_page_break(False)
    pdf.add_page()
    navy = (23, 38, 62)
    teal = (0, 113, 103)

    def text(x, y, msg, size=10, color=navy, bold=False):
        pdf.set_text_color(*color)
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.text(x, y, msg)

    pdf.set_fill_color(*navy)
    pdf.rect(0, 0, 210, 38, "F")
    text(15, 15, "HEMOSCANQUANTUM   /   v1.2", 10, (147, 234, 211), True)
    text(15, 29, "Erythrocyte morphometry", 21, (255, 255, 255), True)
    text(
        15, 49, "SYNTHETIC DEMO" if synthetic else "USER-SUPPLIED FIELD", 10, teal, True
    )
    text(118, 49, f"Analysis scale   {result.scale:.4f} µm/px")
    text(15, 63, result.flag, 18, navy, True)
    m = result.medians
    values = [
        ("Candidates", str(len(result.cells))),
        ("Median diameter", f"{m['diameter_um']:.2f} µm" if m else "N/A"),
        ("Circularity", f"{m['circularity']:.3f}" if m else "N/A"),
        ("Pallor ratio", f"{m['pallor_ratio']:.1%}" if m else "N/A"),
    ]
    for i, (label, value) in enumerate(values):
        x = 15 + i * 45.5
        pdf.set_fill_color(237, 246, 245)
        pdf.rect(x, 70, 43.5, 22, "F")
        text(x + 3, 78, label, 9)
        text(x + 3, 87, value, 13, teal, True)
    text(15, 103, "Annotated field", 12, navy, True)
    image = Image.fromarray(result.overlay)
    factor = min(180 / image.width, 113 / image.height)
    w, h = image.width * factor, image.height * factor
    pdf.image(image, x=(210 - w) / 2, y=108 + (113 - h) / 2, w=w, h=h)
    text(
        15,
        230,
        "Blue = microcytic     Green = normocytic     Purple = macrocytic     Amber dot = hypochromic",
        9,
    )
    text(
        15,
        241,
        "Size uses median equivalent diameter. Pallor is a diameter ratio. All summaries use medians.",
        9,
    )
    text(
        15,
        248,
        "Review contours and calibration. Stain, blur, clumping and artifacts may distort estimates.",
        9,
    )
    text(
        15,
        255,
        "These image features cannot establish or exclude anemia. No hemoglobin or MCV is measured.",
        9,
    )
    pdf.set_fill_color(255, 242, 223)
    pdf.rect(15, 265, 180, 16, "F")
    text(20, 275, DISCLAIMER, 10, (124, 65, 11), True)
    return bytes(pdf.output())
