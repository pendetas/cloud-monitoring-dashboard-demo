import dash
from dash import dcc, html, Input, Output, State
import dash_bootstrap_components as dbc
from ec2_module import EC2Dashboard, render_ec2_module
from cost_module import CostMonitor
from cost_grid import render_cost_grid, register_grid_callbacks, set_cost_monitor
from jira_module import render_jira_grid, register_jira_callbacks
from vulnerability_module import render_vulnerability_grid, register_vulnerability_callbacks, initialize_vulnerability_cache
from colors import *
from portfolio_demo import PORTFOLIO_OFFLINE_MODE, PORTFOLIO_MODE_LABEL

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP], suppress_callback_exceptions=True)
app.title = "Cloud Monitoring Dashboard"

cost_monitor = CostMonitor(app=app)  
ec2_dashboard = EC2Dashboard()

# Set the global cost_monitor instance for cost_grid
set_cost_monitor(cost_monitor)

app.index_string = '''
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <style>
            /* Dropdown Dark Theme */
            .custom-dropdown .Select-control {
                background-color: ''' + SURFACE_INTERACTIVE + ''' !important;
                border: 1px solid ''' + SURFACE_BORDER + ''' !important;
                color: ''' + TEXT_SECONDARY + ''' !important;
            }
            .custom-dropdown .Select-input > input {
                color: ''' + TEXT_SECONDARY + ''' !important;
            }
            .custom-dropdown .Select-placeholder {
                color: ''' + TEXT_MUTED + ''' !important;
            }
            .custom-dropdown .Select-menu-outer {
                background-color: ''' + SURFACE_INTERACTIVE + ''' !important;
                border: 1px solid ''' + SURFACE_BORDER + ''' !important;
            }
            .custom-dropdown .Select-option {
                background-color: ''' + SURFACE_INTERACTIVE + ''' !important;
                color: ''' + TEXT_SECONDARY + ''' !important;
            }
            .custom-dropdown .Select-option:hover {
                background-color: ''' + SURFACE_BORDER + ''' !important;
            }
            .custom-dropdown .Select-option.is-selected {
                background-color: ''' + PRIMARY + ''' !important;
            }
            .custom-dropdown .Select-value-label {
                color: ''' + TEXT_SECONDARY + ''' !important;
            }
            
            /* DatePicker Dark Theme - Minimal */
            .DateInput, .DateRangePickerInput {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                border: 1px solid ''' + SURFACE_BORDER + ''' !important;
                border-radius: 4px !important;
            }
            
            /* Target DatePickerRange Input Font - More Specific */
            #custom-date-range input[type="text"],
            #custom-date-range input,
            div[id="custom-date-range"] input,
            div[id="custom-date-range"] .DateInput_input,
            div[id="custom-date-range"] .DateRangePickerInput_input {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
                font-size: 14px !important;
                font-weight: 400 !important;
                background-color: ''' + SURFACE_BORDER + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
                border: none !important;
            }
            
            /* DatePickerRange Arrow Between Inputs - Multiple Selectors */
            #custom-date-range .DateRangePickerInput__arrow,
            #custom-date-range .DateRangePickerInput_arrow,
            #custom-date-range .DateRangePickerInput__arrow svg,
            #custom-date-range .DateRangePickerInput_arrow svg,
            div[id="custom-date-range"] .DateRangePickerInput__arrow,
            div[id="custom-date-range"] .DateRangePickerInput_arrow {
                color: white !important;
                fill: white !important;
            }
            
            /* Force Font Override - Maximum Specificity */
            body div#custom-date-range input {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
                font-size: 14px !important;
            }
            
            .DateInput_input::placeholder {
                color: ''' + TEXT_MUTED + ''' !important;
            }
            
            .DateInput_input:focus {
                background-color: ''' + SURFACE_ELEVATED + ''' !important;
            }
            
            /* Calendar Popup - Standardized Gray */
            .DateRangePicker_picker,
            .SingleDatePicker_picker {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                border: 1px solid ''' + SURFACE_BORDER + ''' !important;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3) !important;
            }
            
            /* Calendar Days - Unified Gray Theme */
            .CalendarDay,
            .CalendarDay__default {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
                border: 1px solid ''' + SURFACE_INTERACTIVE + ''' !important;
            }
            
            .CalendarDay:hover,
            .CalendarDay__default:hover {
                background-color: ''' + SURFACE_ELEVATED + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            /* Selected days - Keep gray but slightly lighter */
            .CalendarDay__selected,
            .CalendarDay__selected_span {
                background-color: ''' + SURFACE_ELEVATED + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
                border: 1px solid ''' + TEXT_MUTED + ''' !important;
            }
            
            .CalendarDay__selected:hover,
            .CalendarDay__selected_span:hover {
                background-color: ''' + SURFACE_INTERACTIVE + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            /* Navigation Buttons - Standardized Gray */
            .DayPickerNavigation_button {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                border: 1px solid ''' + SURFACE_INTERACTIVE + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            .DayPickerNavigation_button:hover {
                background-color: ''' + SURFACE_ELEVATED + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            /* All Calendar Container Elements - Unified Gray */
            .DateRangePicker_picker,
            .SingleDatePicker_picker,
            .DayPicker,
            .DayPicker_month,
            .CalendarMonth,
            .CalendarMonthGrid,
            .CalendarMonth_table {
                background-color: ''' + SURFACE_BORDER + ''' !important;
            }
            
            /* Simplified calendar header and week labels */
            .CalendarMonth_caption,
            .CalendarMonth_caption strong,
            .DayPicker_weekHeader,
            .DayPicker_weekHeader_li,
            .DayPicker_weekHeaders,
            .DayPicker_weekHeader_ul {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            /* Additional Calendar Elements - Ensure Complete Gray Coverage */
            .CalendarDay_day,
            .CalendarDay__outside,
            .CalendarDay__blocked_minimum_nights,
            .CalendarDay__blocked_calendar,
            .DayPickerKeyboardShortcuts_panel {
                background-color: ''' + SURFACE_BORDER + ''' !important;
                color: ''' + TEXT_PRIMARY + ''' !important;
            }
            
            /* Loading bar animation */
            @keyframes loading-bar {
                0% { transform: translateX(-100%); }
                50% { transform: translateX(0%); }
                100% { transform: translateX(100%); }
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
'''


# Dark professional app layout
app.layout = html.Div([
    dcc.Store(id='accounts-store', data=ec2_dashboard.accounts),  # Initialize with preloaded EC2 accounts (default module)
    dcc.Store(id='current-account-index', data=0),
    dcc.Store(id='auto-refresh-enabled', data=True),
    dcc.Store(id='sidebar-collapsed', data=False),
    dcc.Store(id='current-module', data='ec2-state'),
    
    # Interval component for auto-refresh
    dcc.Interval(
        id='interval-component',
        interval=10*1000,  # 10 seconds
        n_intervals=0,
        disabled=False  # Will be controlled by auto-refresh toggle
    ),
    
    # Main container
    html.Div([
        # Sidebar with integrated toggle
        html.Div([
            # Sidebar header with integrated toggle
            html.Div([
                html.Div([
                    html.H2("Cloud Monitoring Dashboard", style={
                        'fontSize': '18px',
                        'fontWeight': '700',
                        'margin': '0',
                        'flex': '1'
                    }),
                    html.Button("✕", 
                               id="sidebar-toggle",
                               style={
                                   'padding': '4px 8px',
                                   'border': f'1px solid {SURFACE_BORDER}',
                                   'borderRadius': '4px',
                                   'cursor': 'pointer',
                                   'fontSize': '12px',
                                   'width': '28px',
                                   'height': '28px',
                                   'display': 'flex',
                                   'alignItems': 'center',
                                   'justifyContent': 'center'
                               })
                ], style={
                    'display': 'flex',
                    'alignItems': 'center',
                    'justifyContent': 'space-between',
                    'marginBottom': '24px'
                }),
                
                # Navigation
                html.Nav([
                    html.Div("MODULES", style={
                        'fontSize': '11px',
                        'fontWeight': '600',
                        'textTransform': 'uppercase',
                        'letterSpacing': '0.05em',
                        'marginBottom': '12px'
                    }),
                    
                    # EC2 Module
                    html.A([
                        html.Div([
                            html.Span("🖥️", style={'marginRight': '8px', 'fontSize': '12px'}),
                            html.Span("EC2 Instances", style={'fontWeight': '500', 'fontSize': '13px'})
                        ], style={'display': 'flex', 'alignItems': 'center'})
                    ], 
                    id="ec2-module-btn",
                    style={
                        'display': 'block',
                        'padding': '8px 12px',
                        'fontSize': '13px',
                        'fontWeight': '500',
                        'backgroundColor': PRIMARY_ALPHA_10,
                        'border': f'1px solid {PRIMARY_ALPHA_20}',
                        'borderRadius': '6px',
                        'marginBottom': '6px',
                        'cursor': 'pointer',
                        'transition': 'all 0.2s ease',
                        'textDecoration': 'none'
                    }),
                    
                    # Cost Monitor Module
                    html.A([
                        html.Div([
                            html.Span("💰", style={'marginRight': '8px', 'fontSize': '12px'}),
                            html.Span("Cost Monitor", style={'fontWeight': '500', 'fontSize': '13px'})
                        ], style={'display': 'flex', 'alignItems': 'center'})
                    ], 
                    id="cost-module-btn",
                    style={
                        'display': 'block',
                        'padding': '8px 12px',
                        'fontSize': '13px',
                        'fontWeight': '500',
                        'border': '1px solid transparent',
                        'borderRadius': '6px',
                        'marginBottom': '6px',
                        'cursor': 'pointer',
                        'transition': 'all 0.2s ease',
                        'textDecoration': 'none'
                    }),
                    
                    # JIRA Module
                    html.A([
                        html.Div([
                            html.Span("📊", style={'marginRight': '8px', 'fontSize': '12px'}),
                            html.Span("JIRA Burndown", style={'fontWeight': '500', 'fontSize': '13px'})
                        ], style={'display': 'flex', 'alignItems': 'center'})
                    ], 
                    id="jira-module-btn",
                    style={
                        'display': 'block',
                        'padding': '8px 12px',
                        'fontSize': '13px',
                        'fontWeight': '500',
                        'border': '1px solid transparent',
                        'borderRadius': '6px',
                        'marginBottom': '6px',
                        'cursor': 'pointer',
                        'transition': 'all 0.2s ease',
                        'textDecoration': 'none'
                    }),
                    
                    # Vulnerability Module
                    html.A([
                        html.Div([
                            html.Span("🛡️", style={'marginRight': '8px', 'fontSize': '12px'}),
                            html.Span("AWS Inspector Vulnerability Assessment", style={'fontWeight': '500', 'fontSize': '13px'})
                        ], style={'display': 'flex', 'alignItems': 'center'})
                    ], 
                    id="vuln-module-btn",
                    style={
                        'display': 'block',
                        'padding': '8px 12px',
                        'fontSize': '13px',
                        'fontWeight': '500',
                        'border': '1px solid transparent',
                        'borderRadius': '6px',
                        'marginBottom': '6px',
                        'cursor': 'pointer',
                        'transition': 'all 0.2s ease',
                        'textDecoration': 'none'
                    }),
                    
                    # Future modules placeholder
                    html.Div([
                        html.Span("🔮", style={'marginRight': '8px', 'fontSize': '12px', 'opacity': '0.5'}),
                        html.Span("Analytics", style={'fontWeight': '500', 'fontSize': '13px'})
                    ], style={
                        'display': 'flex',
                        'alignItems': 'center',
                        'padding': '8px 12px',
                        'fontSize': '13px',
                        'marginBottom': '6px',
                        'opacity': '0.5'
                    })
                ])  
            ]),  
            
            # Sidebar footer
            html.Div([
                html.Hr(style={'border': 'none', 'borderTop': f'1px solid {SURFACE_INTERACTIVE}', 'margin': '16px 0'}),
                 
                dbc.Button("🔄 Reload Config", 
                          id="reload-config", 
                          style={
                              'width': '100%',
                              'fontSize': '12px',
                              'padding': '8px 12px',
                              'backgroundColor': SURFACE_INTERACTIVE,
                              'borderColor': SURFACE_BORDER,
                              'color': TEXT_MUTED
                          })
            ], style={'marginTop': 'auto'})  # ✅ FIXED: Closed sidebar footer div
            
        ], id="sidebar", style={
            'width': '240px',
            'backgroundColor': BG_SIDEBAR,
            'borderRight': f'1px solid {SURFACE_ELEVATED}',
            'height': '100vh',
            'position': 'fixed',
            'left': '0',
            'top': '0',
            'display': 'flex',
            'flexDirection': 'column',
            'padding': '16px',
            'zIndex': '10'
        }),  
        
        # Collapsed sidebar toggle button (only visible when sidebar is collapsed)
        html.Button("☰", 
                   id="collapsed-sidebar-toggle",
                   style={
                       'position': 'fixed',
                       'top': '16px',
                       'left': '16px',
                       'padding': '8px 12px',
                       'border': f'1px solid {SURFACE_BORDER}',
                       'borderRadius': '6px',
                       'cursor': 'pointer',
                       'fontSize': '14px',
                       'zIndex': '20',
                       'display': 'none'  # Hidden by default
                   }),
        
        # Main content - no top bar, full width utilization
        html.Div([
            html.Div([
                html.Span(PORTFOLIO_MODE_LABEL, style={
                    'fontSize': '12px',
                    'fontWeight': '600',
                    'color': TEXT_PRIMARY
                }),
                html.Span(
                    "Local sample data only. Live AWS, S3, and JIRA calls are disabled for showcase mode.",
                    style={'fontSize': '12px', 'color': TEXT_MUTED, 'marginLeft': '10px'}
                )
            ], style={
                'display': 'flex' if PORTFOLIO_OFFLINE_MODE else 'none',
                'alignItems': 'center',
                'padding': '10px 14px',
                'margin': '24px 24px 0 24px',
                'backgroundColor': SURFACE_ELEVATED,
                'border': f'1px solid {PRIMARY_ALPHA_20}',
                'borderRadius': '8px'
            }),

            # Controls bar - fixed at top of main content
            html.Div([
                # Current account section
                html.Div([
                    html.Div("CURRENT ACCOUNT", id="current-account-label", style={
                        'fontSize': '11px',
                        'fontWeight': '600',
                        'marginBottom': '6px',
                        'textTransform': 'uppercase',
                        'letterSpacing': '0.05em'
                    }),
                    html.Div([
                        # Always include dropdown but hide/show based on auto-refresh state
                        dcc.Dropdown(
                            id='account-selector',
                            options=[],  # Will be populated by callback
                            value=None,
                            style={
                                'width': '300px',
                                'backgroundColor': SURFACE_INTERACTIVE,
                                'border': 'none',
                                'fontSize': '14px'
                                
                            },
                            className='custom-dropdown'
                        ),
                        # Auto-refresh info (shown when auto-refresh is enabled)
                        html.Div(id='current-account-display', children=[], style={
                            'display': 'flex',
                            'alignItems': 'center'
                        }),
                        # Vulnerability account label (only shown for vulnerability module)
                        html.Div("CURRENT ACCOUNT", id="vulnerability-account-label", style={
                            'fontSize': '11px',
                            'fontWeight': '600',
                            'marginBottom': '6px',
                            'textTransform': 'uppercase',
                            'letterSpacing': '0.05em',
                            'display': 'none'  # Hidden by default
                        }),
                        # Vulnerability account selector (only shown for vulnerability module)
                        dcc.Dropdown(
                            id='vulnerability-account-selector',
                            options=[],  # Will be populated by callback
                            value=None,
                            style={
                                'width': '300px',
                                'backgroundColor': SURFACE_INTERACTIVE,
                                'border': 'none',
                                'fontSize': '14px',
                                'display': 'none'  # Hidden by default
                            },
                            className='custom-dropdown'
                        )
                    ])
                ], id='current-account-section', style={'minWidth': '0', 'flex': '1'}),
                
                # Auto-refresh toggle section
                html.Div([
                    html.Div("AUTO-REFRESH", style={
                        'fontSize': '11px',
                        'fontWeight': '600',
                        'marginBottom': '6px',
                        'textTransform': 'uppercase',
                        'letterSpacing': '0.05em'
                    }),
                    html.Div([
                        dbc.Switch(
                            id="auto-refresh-toggle",
                            value=True,  # Default to enabled
                            style={'transform': 'scale(0.8)'}
                        ),
                        html.Span(id='auto-refresh-status', children="Enabled", style={
                            'fontSize': '13px',
                            'color': STATUS_CONNECTED,
                            'marginLeft': '8px'
                        })
                    ], style={
                        'display': 'flex',
                        'alignItems': 'center'
                    })
                ], id='auto-refresh-section', style={'minWidth': '120px', 'flex': '0 0 auto'}),
                
                # Status section
                html.Div([
                    html.Div("STATUS", style={
                        'fontSize': '11px',
                        'fontWeight': '600',
                        'marginBottom': '6px',
                        'textTransform': 'uppercase',
                        'letterSpacing': '0.05em'
                    }),
                    html.Div([  # ✅ FIXED: Simplified structure
                        html.Span(id='status-indicator', children="●", style={
                            'color': STATUS_CONNECTED, 
                            'marginRight': '6px', 
                            'fontSize': '12px'
                        }),
                        html.Span(id='status-text', children="Connected", style={
                            'fontSize': '13px',
                            'color': STATUS_CONNECTED
                        })
                    ], style={
                        'display': 'flex',
                        'alignItems': 'center'
                    })
                ], id='status-section', style={'minWidth': '100px', 'flex': '0 0 auto'})
                
            ], id='controls-bar', style={
                'display': 'flex',
                'gap': '24px',
                'alignItems': 'flex-start',
                'padding': '14px 16px',
                'borderRadius': '8px',
                'margin': '24px 24px 0 24px',
                'width': 'calc(100% - 48px)',
                'border': '3px solid white',
                'boxSizing': 'border-box'
            }),
            
            # Dashboard content with full width
            html.Div(id="dashboard-content", style={
                'padding': '24px',
                'width': '100%',
                'maxWidth': 'none'
            }),
            
            # Alert area positioned fixed
            html.Div(id="alert-area", style={
                'position': 'fixed',
                'top': '16px',
                'right': '16px',
                'zIndex': '30'
            })
            
        ], id="main-content", style={
            'marginLeft': '240px',
            'minHeight': '100vh',
            'backgroundColor': BG_MAIN,
            'width': 'calc(100vw - 240px)',  # Full width minus sidebar
            'maxWidth': 'none'
        })
        
    ], style={'display': 'flex', 'width': '100vw'})
    
], style={
    'fontFamily': '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    'backgroundColor': BG_MAIN,
    'color': TEXT_SECONDARY,
    'width': '100vw',
    'overflow': 'hidden'
})



# Callbacks
@app.callback(
    [Output("auto-refresh-enabled", "data"), Output("interval-component", "disabled")],
    [Input("auto-refresh-toggle", "value"), Input("current-module", "data")]
)
def toggle_auto_refresh(is_enabled, current_module):
    should_disable = not is_enabled or current_module in ['cost-monitor', 'jira-burndown', 'vulnerability']
    return is_enabled, should_disable

@app.callback(
    [Output("account-selector", "options"), Output("account-selector", "value"),
     Output("account-selector", "style"), Output("current-account-display", "children"),
     Output("current-account-display", "style"), Output("auto-refresh-status", "children"),
     Output("auto-refresh-status", "style"), Output("status-indicator", "style"),
     Output("status-text", "children"), Output("status-text", "style")],
    [Input("accounts-store", "data"), Input("auto-refresh-enabled", "data"), Input("current-module", "data")],
    [State("account-selector", "value")]
)
def update_controls_bar(accounts_data, auto_refresh_enabled, current_module, current_dropdown_value):
    if not accounts_data:
        return [], None, {'display': 'none'}, [], {'display': 'none'}, "Disabled", {'fontSize': '13px', 'color': STATUS_ERROR, 'marginLeft': '8px'}, {'color': TEXT_SUBTLE, 'marginRight': '6px', 'fontSize': '12px'}, "No accounts", {'fontSize': '13px', 'color': TEXT_SUBTLE}
    
    # Setup account data based on module
    if current_module == 'cost-monitor':
        unique_accounts = cost_monitor.get_unique_account_names(accounts_data)
        dropdown_options = [{'label': account, 'value': account} for account in unique_accounts]
        account_list = unique_accounts
        dropdown_value = unique_accounts[0] if unique_accounts else None
    elif current_module == 'jira-burndown':
        dropdown_options = []
        account_list = []
        dropdown_value = None
    else:  # EC2 Module
        all_accounts = list(accounts_data.keys())
        dropdown_options = [{'label': account, 'value': account} for account in all_accounts]
        account_list = all_accounts
        dropdown_value = all_accounts[0] if all_accounts else None
    
    # Handle dropdown value updates
    ctx = dash.callback_context
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
    
    if not (triggered_id in ['accounts-store', 'auto-refresh-enabled', 'current-module'] or 
            current_dropdown_value is None or 
            current_dropdown_value not in account_list):
        dropdown_value = dash.no_update
    
    # Define common styles
    base_dropdown_style = {
        'width': '300px',
        'backgroundColor': SURFACE_INTERACTIVE,
        'border': 'none',
        'fontSize': '14px'
    }
    offline_indicator_style = {'color': INFO, 'marginRight': '6px', 'fontSize': '12px'}
    offline_text_style = {'fontSize': '13px', 'color': INFO}
    
    # Module-specific UI configuration
    if current_module == 'cost-monitor':
        dropdown_style = {**base_dropdown_style, 'display': 'none'}
        current_account_display = [html.Span("Grid Overview - Click any account for details", style={
            'fontWeight': '500', 'color': TEXT_MUTED, 'fontSize': '14px'
        })]
        current_account_style = {'display': 'flex', 'alignItems': 'center'}
        refresh_status = "Manual Only"
        refresh_style = {'fontSize': '13px', 'color': TEXT_MUTED, 'marginLeft': '8px'}
        status_indicator_style = offline_indicator_style if PORTFOLIO_OFFLINE_MODE else {'color': TEXT_MUTED, 'marginRight': '6px', 'fontSize': '12px'}
        status_text = PORTFOLIO_MODE_LABEL if PORTFOLIO_OFFLINE_MODE else "Manual"
        status_text_style = offline_text_style if PORTFOLIO_OFFLINE_MODE else {'fontSize': '13px', 'color': TEXT_SUBTLE}
        
    elif current_module == 'jira-burndown':
        dropdown_style = {'display': 'none'}
        current_account_display = [html.Span("Active Sprint Burndown Overview", style={
            'fontWeight': '500', 'color': TEXT_MUTED, 'fontSize': '15px'
        })]
        current_account_style = {'display': 'flex', 'alignItems': 'center'}
        # These sections are hidden, so values don't matter
        refresh_status = ""
        refresh_style = {'display': 'none'}
        status_indicator_style = {'display': 'none'}
        status_text = ""
        status_text_style = {'display': 'none'}
        
    elif current_module == 'vulnerability':
        dropdown_style = {'display': 'none'}
        current_account_display = []
        current_account_style = {'display': 'flex', 'alignItems': 'center'}
        refresh_status = ""
        refresh_style = {'display': 'none'}
        status_indicator_style = {'display': 'none'}
        status_text = ""
        status_text_style = {'display': 'none'}
        
    elif auto_refresh_enabled:  # EC2 Auto-refresh mode
        dropdown_style = {**base_dropdown_style, 'display': 'none'}
        current_account_display = [html.Span("Auto-cycling through accounts", style={
            'fontWeight': '500', 'color': TEXT_MUTED, 'fontSize': '14px'
        })]
        current_account_style = {'display': 'flex', 'alignItems': 'center'}
        refresh_status = "Enabled"
        refresh_style = {'fontSize': '13px', 'color': STATUS_CONNECTED, 'marginLeft': '8px'}
        status_indicator_style = offline_indicator_style if PORTFOLIO_OFFLINE_MODE else {'color': STATUS_CONNECTED, 'marginRight': '6px', 'fontSize': '12px'}
        status_text = PORTFOLIO_MODE_LABEL if PORTFOLIO_OFFLINE_MODE else "Connected"
        status_text_style = offline_text_style if PORTFOLIO_OFFLINE_MODE else {'fontSize': '13px', 'color': SUCCESS}
        
    else:  # EC2 Manual mode
        dropdown_style = {**base_dropdown_style, 'display': 'block'}
        current_account_display = []
        current_account_style = {'display': 'none', 'alignItems': 'center'}
        refresh_status = "Disabled"
        refresh_style = {'fontSize': '13px', 'color': STATUS_ERROR, 'marginLeft': '8px'}
        status_indicator_style = offline_indicator_style if PORTFOLIO_OFFLINE_MODE else {'color': TEXT_SUBTLE, 'marginRight': '6px', 'fontSize': '12px'}
        status_text = PORTFOLIO_MODE_LABEL if PORTFOLIO_OFFLINE_MODE else "Manual"
        status_text_style = offline_text_style if PORTFOLIO_OFFLINE_MODE else {'fontSize': '13px', 'color': TEXT_SUBTLE}
    
    return (dropdown_options, dropdown_value, dropdown_style, current_account_display,
            current_account_style, refresh_status, refresh_style, status_indicator_style,
            status_text, status_text_style)

@app.callback(
    [Output("current-module", "data"), Output("ec2-module-btn", "style"), 
     Output("cost-module-btn", "style"), Output("jira-module-btn", "style"),
     Output("vuln-module-btn", "style")],
    [Input("ec2-module-btn", "n_clicks"), Input("cost-module-btn", "n_clicks"), 
     Input("jira-module-btn", "n_clicks"), Input("vuln-module-btn", "n_clicks")],
    [State("current-module", "data")]
)
def handle_module_selection(ec2_clicks, cost_clicks, jira_clicks, vuln_clicks, current_module):
    ctx = dash.callback_context
    
    # Default styles
    inactive_style = {
        'display': 'block',
        'padding': '8px 12px',
        'fontSize': '13px',
        'fontWeight': '500',
        'backgroundColor': 'transparent',
        'border': '1px solid transparent',
        'borderRadius': '6px',
        'marginBottom': '6px',
        'cursor': 'pointer',
        'transition': 'all 0.2s ease',
        'textDecoration': 'none'
    }
    
    active_style = {
        'display': 'block',
        'padding': '8px 12px',
        'fontSize': '13px',
        'fontWeight': '500',
        'color': PRIMARY,
        'backgroundColor': PRIMARY_ALPHA_10,
        'border': f'1px solid {PRIMARY_ALPHA_20}',
        'borderRadius': '6px',
        'marginBottom': '6px',
        'cursor': 'pointer',
        'transition': 'all 0.2s ease',
        'textDecoration': 'none'
    }
    
    if not ctx.triggered:
        # Default to EC2 module
        return 'ec2-state', active_style, inactive_style, inactive_style, inactive_style
    
    button_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    if button_id == 'ec2-module-btn':
        return 'ec2-state', active_style, inactive_style, inactive_style, inactive_style
    elif button_id == 'cost-module-btn':
        return 'cost-monitor', inactive_style, active_style, inactive_style, inactive_style
    elif button_id == 'jira-module-btn':
        return 'jira-burndown', inactive_style, inactive_style, active_style, inactive_style
    elif button_id == 'vuln-module-btn':
        return 'vulnerability', inactive_style, inactive_style, inactive_style, active_style
    
    # Default
    return 'ec2-state', active_style, inactive_style, inactive_style, inactive_style

@app.callback(
    [Output('vulnerability-account-selector', 'options'),
     Output('vulnerability-account-selector', 'value'),
     Output('vulnerability-account-selector', 'style')],
    [Input('current-module', 'data')],
    prevent_initial_call=False
)
def update_vulnerability_account_selector(current_module):
    """Populate vulnerability account dropdown when module is selected"""
    if current_module != 'vulnerability':
        # Hide dropdown for other modules
        return [], None, {'width': '300px', 'backgroundColor': SURFACE_INTERACTIVE, 'border': 'none', 'fontSize': '14px', 'display': 'none'}
    
    # Get accounts from vulnerability module
    try:
        from vulnerability_module import get_aws_accounts
        accounts = get_aws_accounts()
        
        options = [
            {'label': f"{acc['name']}", 'value': acc['account_id']}
            for acc in accounts
        ]
        
        first_value = accounts[0]['account_id'] if accounts else None
        
        dropdown_style = {'width': '300px', 'backgroundColor': SURFACE_INTERACTIVE, 'border': 'none', 'fontSize': '14px', 'display': 'block'}
        
        return options, first_value, dropdown_style
    except Exception as e:
        print(f"Error loading vulnerability accounts: {e}")
        return [], None, {'width': '300px', 'backgroundColor': SURFACE_INTERACTIVE, 'border': 'none', 'fontSize': '14px', 'display': 'none'}

@app.callback(
    [Output('current-account-section', 'style'),
     Output('auto-refresh-section', 'style'), 
     Output('status-section', 'style'),
     Output('auto-refresh-toggle', 'disabled'),
     Output('current-account-label', 'style'),
     Output('vulnerability-account-label', 'style')],
    [Input('current-module', 'data')]
)
def control_module_specific_ui(current_module):
    """Hide/show controls based on active module"""
    
    if current_module == 'cost-monitor':
        current_account_style = {'minWidth': '0', 'flex': '1'}
        auto_refresh_style = {'display': 'none'}
        status_style = {'display': 'none'}
        toggle_disabled = True
        current_account_label_style = {'display': 'none'}  # Hide "CURRENT ACCOUNT" label
        vulnerability_account_label_style = {'display': 'none'}
        
    elif current_module == 'jira-burndown':
        current_account_style = {'minWidth': '0', 'flex': '1'}  # Show current account section
        auto_refresh_style = {'display': 'none'}  # Show auto-refresh section
        status_style = {'display': 'none'}  # Show status section
        toggle_disabled = True
        current_account_label_style = {'display': 'none'}  # Hide "CURRENT ACCOUNT" label
        vulnerability_account_label_style = {'display': 'none'}
        
    elif current_module == 'vulnerability':
        current_account_style = {'minWidth': '0', 'flex': '1'}
        auto_refresh_style = {'display': 'none'}
        status_style = {'display': 'none'}
        toggle_disabled = True
        current_account_label_style = {'display': 'none'}  # Hide "CURRENT ACCOUNT" label
        vulnerability_account_label_style = {
            'fontSize': '11px',
            'fontWeight': '600',
            'marginBottom': '6px',
            'textTransform': 'uppercase',
            'letterSpacing': '0.05em'
        } 
        
    else:  # EC2 or other modules
        # EC2: Show all sections
        current_account_style = {'minWidth': '0', 'flex': '1'}
        auto_refresh_style = {'minWidth': '120px', 'flex': '0 0 auto'}
        status_style = {'minWidth': '100px', 'flex': '0 0 auto'}
        toggle_disabled = False
        current_account_label_style = {
            'fontSize': '11px',
            'fontWeight': '600',
            'marginBottom': '6px',
            'textTransform': 'uppercase',
            'letterSpacing': '0.05em'
        }  
        vulnerability_account_label_style = {'display': 'none'}
    
    return current_account_style, auto_refresh_style, status_style, toggle_disabled, current_account_label_style, vulnerability_account_label_style

@app.callback(
    [Output("sidebar", "style"), Output("main-content", "style"), 
     Output("sidebar-toggle", "children"), Output("sidebar-collapsed", "data"),
     Output("collapsed-sidebar-toggle", "style")],
    [Input("sidebar-toggle", "n_clicks"), Input("collapsed-sidebar-toggle", "n_clicks")],
    [State("sidebar-collapsed", "data")]
)
def toggle_sidebar(sidebar_clicks, collapsed_clicks, is_collapsed):
    ctx = dash.callback_context
    if ctx.triggered:
        is_collapsed = not is_collapsed
    
    if is_collapsed:
        # Collapsed sidebar
        sidebar_style = {
            'width': '240px',
            'backgroundColor': BG_SIDEBAR,
            'borderRight': f'1px solid {SURFACE_ELEVATED}',
            'height': '100vh',
            'position': 'fixed',
            'left': '0',
            'top': '0',
            'display': 'flex',
            'flexDirection': 'column',
            'padding': '16px',
            'zIndex': '10',
            'transform': 'translateX(-100%)',
            'transition': 'transform 0.3s ease'
        }
        main_content_style = {
            'marginLeft': '0px',
            'minHeight': '100vh',
            'backgroundColor': BG_MAIN,
            'width': '100vw',  # Full width when sidebar is collapsed
            'maxWidth': 'none',
            'transition': 'all 0.3s ease'
        }
        toggle_button_text = "✕"
        # Show collapsed toggle button
        collapsed_toggle_style = {
            'position': 'fixed',
            'top': '16px',
            'left': '16px',
            'padding': '8px 12px',
            'color': TEXT_MUTED,
            'backgroundColor': SURFACE_INTERACTIVE,
            'border': f'1px solid {SURFACE_BORDER}',
            'borderRadius': '6px',
            'cursor': 'pointer',
            'fontSize': '14px',
            'zIndex': '20',
            'display': 'block'
        }
    else:
        # Expanded sidebar
        sidebar_style = {
            'width': '240px',
            'backgroundColor': BG_SIDEBAR,
            'borderRight': f'1px solid {SURFACE_ELEVATED}',
            'height': '100vh',
            'position': 'fixed',
            'left': '0',
            'top': '0',
            'display': 'flex',
            'flexDirection': 'column',
            'padding': '16px',
            'zIndex': '10',
            'transform': 'translateX(0%)',
            'transition': 'transform 0.3s ease'
        }
        main_content_style = {
            'marginLeft': '240px',
            'minHeight': '100vh',
            'backgroundColor': BG_MAIN,
            'width': 'calc(100vw - 240px)',  # Full width minus sidebar
            'maxWidth': 'none',
            'transition': 'all 0.3s ease'
        }
        toggle_button_text = "✕"
        # Hide collapsed toggle button
        collapsed_toggle_style = {
            'position': 'fixed',
            'top': '16px',
            'left': '16px',
            'padding': '8px 12px',
            'border': f'1px solid {SURFACE_BORDER}',
            'borderRadius': '6px',
            'cursor': 'pointer',
            'fontSize': '14px',
            'zIndex': '20',
            'display': 'none'
        }
    
    return sidebar_style, main_content_style, toggle_button_text, is_collapsed, collapsed_toggle_style


# Remove the old callback and keep only the new one that handles both module switching and refreshing
@app.callback(
    [Output("accounts-store", "data"), Output("alert-area", "children")],
    [Input("current-module", "data"), Input("reload-config", "n_clicks")],
    [State("accounts-store", "data")]
)
def update_accounts(current_module, reload_clicks, existing_accounts):
    ctx = dash.callback_context
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
    
    if triggered_id == "reload-config" and reload_clicks:
        # Clear existing accounts and reload from config
        ec2_dashboard.accounts = {}
        ec2_dashboard.session_cache = {}
        cost_monitor.accounts = {}
        cost_monitor.session_cache = {}
        
        # Reload both modules
        ec2_dashboard.load_accounts_from_config()
        cost_monitor.load_accounts_from_config()
        
        # Return accounts based on current module
        accounts = cost_monitor.accounts if current_module == 'cost-monitor' else ec2_dashboard.accounts
        alert = dbc.Alert(f"✅ Config reloaded! Loaded {len(accounts)} accounts.", color="success", duration=3000)
        return accounts, alert
    
    elif triggered_id == "current-module":
        # Switch accounts based on module (accounts are preloaded, so no loading needed)
        if current_module == 'cost-monitor':
            # Return preloaded cost_monitor accounts
            return cost_monitor.accounts, None
        else:  # ec2-state
            # Return preloaded ec2_dashboard accounts
            return ec2_dashboard.accounts, None
    
    return existing_accounts, None

# Register module callbacks
register_grid_callbacks(app)
register_jira_callbacks(app)
register_vulnerability_callbacks(app)


@app.callback(
    [Output("dashboard-content", "children"), Output("current-account-index", "data")],
    [Input("interval-component", "n_intervals"), Input("accounts-store", "data"), Input("current-module", "data"), 
     Input("account-selector", "value"), Input("vulnerability-account-selector", "value")],
    [State("current-account-index", "data"), State("auto-refresh-enabled", "data")],
    prevent_initial_call=True
)
def update_dashboard(n_intervals, accounts_data, current_module, selected_account, selected_vuln_account, current_index, auto_refresh_enabled):  
    if not accounts_data and current_module != 'vulnerability':
        return [html.P("Please add at least one AWS account to view instances.", 
                     style={'color': WARNING, 'padding': '20px'})], 0
    
    ctx = dash.callback_context
    triggered_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
    
    # Handle different modules
    if current_module == 'ec2-state':
        content, new_index = render_ec2_module(accounts_data, current_index, auto_refresh_enabled, n_intervals, selected_account, triggered_id, ec2_dashboard)
        return content, new_index
    elif current_module == 'cost-monitor':
        if triggered_id == 'interval-component':
            return dash.no_update, dash.no_update
        content, new_index = render_cost_grid(accounts_data)
        return content, new_index
    elif current_module == 'jira-burndown':
        if triggered_id == 'current-module':
            content, new_index = render_jira_grid()
            return content, new_index
        else:
            return dash.no_update, dash.no_update
    elif current_module == 'vulnerability':
        # Use selected_vuln_account for vulnerability module
        if triggered_id == 'current-module' or triggered_id == 'vulnerability-account-selector':
            content, new_index = render_vulnerability_grid(selected_vuln_account)
            return content, new_index
        else:
            return dash.no_update, dash.no_update
        


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8050)
