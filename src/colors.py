"""
Simplified 4-Segment Color System for Mandrill Cloud Monitoring Dashboard
Organized by semantic meaning and usage frequency
"""

# =============================================================================
# 1. PRIMARY COLORS - Interactive elements, branding, actions
# =============================================================================
PRIMARY = '#3b82f6'        # Main blue for buttons, links, active states
PRIMARY_HOVER = '#60a5fa'  # Hover state for primary elements
PRIMARY_ALT = '#8b5cf6'    # Purple for secondary actions, custom ranges

# =============================================================================
# 2. SEMANTIC COLORS - Status, feedback, data visualization
# =============================================================================
SUCCESS = '#22c55e'        # Green for success, positive values, 1-month charts
ERROR = '#ef4444'          # Red for errors, danger, average lines
WARNING = '#f97316'        # Orange for warnings, year-to-date, current month
INFO = '#fbbf24'           # Yellow/amber for info, secondary metrics

# =============================================================================
# 3. TEXT COLORS - All text content
# =============================================================================
TEXT_PRIMARY = '#ffffff'    # Pure white for main text
TEXT_SECONDARY = '#f9fafb'  # Soft white for secondary text
TEXT_MUTED = '#9ca3af'      # Gray for muted text, placeholders
TEXT_SUBTLE = '#6b7280'     # Darker gray for subtle text


# 4. SURFACE COLORS - Backgrounds, borders, containers

SURFACE_BLACK = '#000000'     # Pure black for date pickers, special cases
SURFACE_DARK = '#0f172a'      # Main background
SURFACE_ELEVATED = '#1f2937'  # Cards, modals, elevated surfaces
SURFACE_INTERACTIVE = '#374151'  # Buttons, inputs, interactive surfaces
SURFACE_BORDER = '#4b5563'    # Borders, dividers

# =============================================================================
# SEMANTIC ALIASES - Easy-to-understand names for specific use cases
# =============================================================================

# Layout
BG_MAIN = SURFACE_DARK
BG_CARD = SURFACE_ELEVATED
BG_SIDEBAR = '#111827'  # Special case for sidebar

# Interactive elements
BUTTON_PRIMARY = PRIMARY
BUTTON_PRIMARY_HOVER = PRIMARY_HOVER
BUTTON_SECONDARY = SURFACE_INTERACTIVE
BUTTON_BORDER = SURFACE_BORDER

# Charts (most commonly used combinations)
CHART_6_MONTH = PRIMARY_HOVER      # Blue for 6-month charts
# Status indicators
STATUS_CONNECTED = SUCCESS
STATUS_ERROR = ERROR
STATUS_WARNING = WARNING
STATUS_LOADING = TEXT_MUTED

# Special values
TRANSPARENT = 'rgba(0,0,0,0)'

# Alpha variants for transparent backgrounds
PRIMARY_ALPHA_10 = 'rgba(59, 130, 246, 0.1)'  # PRIMARY with 10% opacity
PRIMARY_ALPHA_20 = 'rgba(59, 130, 246, 0.2)'  # PRIMARY with 20% opacity

# Alpha variants for UI components
BLACK_ALPHA_70 = 'rgba(0, 0, 0, 0.7)'         # Black with 70% opacity
BLACK_ALPHA_30 = 'rgba(0, 0, 0, 0.3)'         # Black with 30% opacity  
SURFACE_ALPHA_50 = 'rgba(55, 65, 81, 0.5)'    # Surface with 50% opacity

# =============================================================================
# VULNERABILITY SEVERITY COLORS - Security dashboard
# =============================================================================
SEVERITY_CRITICAL = '#dc2626'       # Strong Red for CRITICAL vulnerabilities
SEVERITY_HIGH = '#f97316'           # Amber/Orange for HIGH severity
SEVERITY_MEDIUM = '#fbbf24'         # Golden Yellow for MEDIUM severity
SEVERITY_LOW = '#10b981'            # Emerald Green for LOW severity
SEVERITY_INFO = '#d1d5db'           # Sky Blue for INFORMATIONAL

# =============================================================================
# INSPECTOR SCORE COLORS - CVSS-based color mapping for Inspector Score
# =============================================================================
INSPECTOR_SCORE_BLUE = '#10b981'      # Green for LOW (0.0-3.9) - matches SEVERITY_LOW
INSPECTOR_SCORE_GREEN = '#fbbf24'     # Yellow for MEDIUM (4.0-6.9) - matches SEVERITY_MEDIUM
INSPECTOR_SCORE_ORANGE = '#f97316'    # Orange for HIGH (7.0-8.9) - matches SEVERITY_HIGH
INSPECTOR_SCORE_RED = '#dc2626'       # Red for CRITICAL (9.0-10.0) - matches SEVERITY_CRITICAL
