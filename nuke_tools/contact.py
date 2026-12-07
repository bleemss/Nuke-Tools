"""Contact matte expressions and bottom-up alpha row detection."""


# Nuke Expression syntax; kept here so boundary behavior can be checked without
# a Nuke installation. Use pixel centers when evaluating the source matte.
CONTACT_MASK = (
    "clamp(a,0,1)*(y>=parent.contact_y)*"
    "(1-clamp((y-parent.contact_y)/max(parent.contact_band,1),0,1))"
)
SECONDARY_CONTACT_MASK = "clamp(a,0,1)*(y<=parent.contact_y)"
# Keep the CornerPin invertible when the projection scale crosses zero.
SECONDARY_SCALE = "max(abs(parent.contact_projection),0.0001)"
SECONDARY_PROJECTION = SECONDARY_SCALE + "*(2*(parent.contact_projection>=0)-1)"
SECONDARY_TRAVEL = (
    "abs(y-parent.contact_y)*sqrt("
    "pow(parent.contact_reach/max(height,1),2)+pow(%s,2))" % SECONDARY_SCALE
)
SECONDARY_FALLOFF = (
    "(1-clamp(parent.contact_falloff,0,1)*clamp((%s)/"
    "max(parent.contact_falloff_distance,1),0,1))" % SECONDARY_TRAVEL
)
SECONDARY_DISTANCE = (
    "abs(y-parent.contact_y)*sqrt(1+pow(parent.contact_reach/"
    "(max(height,1)*%s),2))" % SECONDARY_SCALE
)
CONTACT_ALPHA = "clamp(a*parent.contact_density*parent.contact_strength,0,1)"


def find_contact(height, sample_row, threshold):
    """Return the lowest occupied pixel edge, or None for an empty matte.

    sample_row receives a zero-based row index and returns its mean alpha.
    This detects silhouette extent, not anatomical feet or physical ground.
    """
    if height < 1:
        raise ValueError("Image height must be positive")
    if not 0 < threshold < 1:
        raise ValueError("Threshold must be between 0 and 1")
    for row in range(height):
        if sample_row(row) > threshold:
            return row
    return None
