
from dash import html, dcc
import dash_bootstrap_components as dbc
import pandas as pd
import concurrent.futures
from datetime import datetime, timedelta
from colors import *

# Global cost_monitor instance - will be set by cloud_dashboard
cost_monitor = None

def set_cost_monitor(monitor_instance):
    """Set the global cost_monitor instance"""
    global cost_monitor
    cost_monitor = monitor_instance

def get_all_accounts_summary(accounts_data, skeleton_only=False):
    
    """Fetch 6-month cost data for all accounts in parallel""" 
    
    # Reload cost_monitor accounts to match current accounts_data
    cost_monitor.load_accounts_from_config()
    
    # Return skeleton data immediately if requested
    if skeleton_only:
        return {
            account_name: {
                'total_cost': 0,
                'monthly_data': [],
                'status': 'loading',
                'account': account_name
            }
            for account_name in accounts_data.keys()
        }
    
    def fetch_single_account(account_name):
        """Fetch cost data for one account (runs in separate thread)"""
        try:
            # Use existing function from cost_module.py with grid_view=True for complete months
            full_cost_data = cost_monitor.get_cost_data(account_name, '6month', grid_view=True)
            
            # Extract only what we need for the mini chart
            summary = {
                'total_cost': full_cost_data.get('total_cost', 0),
                'monthly_data': full_cost_data.get('monthly_data', []),
                'status': full_cost_data.get('status', 'error'),
                'account': account_name
            }
            return account_name, summary
            
        except Exception as e:
            print(f"ERROR fetching data for {account_name}: {str(e)}")
            # If one account fails, don't break the entire grid
            error_summary = {
                'total_cost': 0,
                'monthly_data': [],
                'status': 'error',
                'error': str(e),
                'account': account_name
            }
            return account_name, error_summary
 
    # Preserve original account order to prevent card reordering in UI
    original_account_order = list(accounts_data.keys())
    results = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
       
        future_to_account = {
            executor.submit(fetch_single_account, account_name): account_name 
            for account_name in original_account_order
        }
        
        # Collect all results (completed in random order)
        for future in concurrent.futures.as_completed(future_to_account):
            account_name, summary = future.result()
            results.append((account_name, summary))
    
    # Sort results by original account order to maintain consistent UI
    results.sort(key=lambda x: original_account_order.index(x[0]))
    
    # Build ordered dictionary maintaining original sequence
    all_accounts_summary = {account_name: summary for account_name, summary in results}
    
    return all_accounts_summary
def create_mini_chart(cost_data, account_name):
    
    """Create small, simplified line chart for grid cards"""
    
    
    # Handle error cases - return None and we'll handle it in the card
    if not cost_data.get('monthly_data') or cost_data.get('status') == 'error':
        return None
    
    # Convert to DataFrame (same as main chart)
    df = pd.DataFrame(cost_data['monthly_data'])
    
    # Extract display name for title (remove region part)
    display_name = account_name.split(' (')[0] if ' (' in account_name else account_name
    
    fig = cost_monitor.create_chart_figure(
        df, 
        chart_title=f"{display_name}",
        chart_type='line',      # Line for grid overview
        period_type='6month'
    )
    
    # Clean styling - remove all titles and labels completely
    fig.update_layout(
        height=100,
        margin={'t': 5, 'b': 45, 'l': 35, 'r': 15},  # Increased bottom margin to prevent x-axis title clash
        showlegend=False,
        plot_bgcolor='rgba(0,0,0,0)',      
        paper_bgcolor='rgba(0,0,0,0)',
        title="",           
        xaxis_title="Period",      
        yaxis_title="Cost (USD)",     
        font_color='white',
        xaxis_title_font_size=10,
        yaxis_title_font_size=10
    )
    
    # Show numerical tick labels in white - smaller labels
    fig.update_xaxes(showticklabels=True, tickfont_size=8, tickfont_color='white')
    fig.update_yaxes(showticklabels=True, tickfont_size=8, tickfont_color='white')
    
    return fig

def create_account_card(account_name, cost_summary):
    
    """Create account card for display"""

    display_name = account_name.split(' (')[0] if ' (' in account_name else account_name
    
    # Handle loading state
    if cost_summary.get('status') == 'loading':
        return html.Div([
            html.H4(display_name, style={
                'fontSize': '14px',
                'fontWeight': '600',
                'color': WARNING,
                'margin': '0'
            }),
            html.Div([
                html.Div(style={
                    'height': '100px',
                    'background': f'linear-gradient(90deg, {SURFACE_INTERACTIVE} 25%, {SURFACE_BORDER} 50%, {SURFACE_INTERACTIVE} 75%)',
                    'backgroundSize': '200% 100%',
                    'animation': 'shimmer 1.5s infinite',
                    'borderRadius': '4px',
                    'marginTop': '4px'
                })
            ])
        ], style={
            'backgroundColor': BG_CARD,
            'border': f'1px solid {SURFACE_BORDER}',
            'borderRadius': '8px',
            'padding': '6px',
            'height': '140px',
            'display': 'flex',
            'flexDirection': 'column'
        })
    
    # Handle error cases
    if cost_summary.get('status') == 'error':
        return html.Div([
            html.H4(display_name, style={
                'fontSize': '16px',
                'fontWeight': '600',
                'color': TEXT_PRIMARY,
                'margin': '0'
            }),
            html.Div("ERROR: Failed to load cost data", style={
                'fontSize': '14px',
                'color': ERROR,
                'textAlign': 'center',
                'marginTop': '20px'
            })
        ], style={
            'backgroundColor': BG_CARD,
            'border': f'1px solid {ERROR}',
            'borderRadius': '8px',
            'padding': '6px',
            'height': '140px',
            'display': 'flex',
            'flexDirection': 'column'
        })
    
    # Create mini chart
    mini_chart = create_mini_chart(cost_summary, account_name)
    
    return html.Div([
        # Card header with account name only
        html.Div([
            html.Div([
                html.H4(display_name, style={
                    'fontSize': '14px',
                    'fontWeight': '600',
                    'color': WARNING,
                    'margin': '0'
                })
            ])
        ], style={
            'display': 'flex',
            'justifyContent': 'space-between',
            'marginBottom': '4px'
        }),
        
        # Mini chart or error message
        dcc.Graph(
            figure=mini_chart,
            config={'displayModeBar': False},
            style={'height': '100px', 'marginBottom': '2px'}
        ) if mini_chart is not None else html.Div("No chart data available", style={
            'height': '100px',
            'display': 'flex',
            'alignItems': 'center',
            'justifyContent': 'center',
            'color': TEXT_SECONDARY,
            'fontSize': '10px'
        }),
        
        
    ], 
    id={'type': 'account-card', 'account': account_name},  # For click handling
    style={
        'backgroundColor': BG_CARD,
        'border': f'1px solid {SURFACE_BORDER}',
        'borderRadius': '8px',
        'padding': '6px',
        'cursor': 'pointer',
        'height': '140px',
        'display': 'flex',
        'flexDirection': 'column'
    })
def create_detail_popup_modal():
    return dbc.Modal([
        # Modal header with title only (uses built-in close button)
        dbc.ModalHeader(
            dbc.ModalTitle(
                id="popup-modal-title", 
                style={
                    'fontSize': '20px',
                    'fontWeight': '600',
                    'color': TEXT_PRIMARY
                }
            ),
            style={
                'backgroundColor': BG_CARD, 
                'borderBottom': f'1px solid {SURFACE_BORDER}'
            }
        ),
        
        # Modal body with static stores and filter panel
        dbc.ModalBody([
            # Static stores that preserve user selections (never recreated)
            dcc.Store(id='selected-time-period', data='6month'),
            dcc.Store(id='selected-chart-type', data='bar'),
            dcc.Store(id='selected-granularity', data='MONTHLY'),
            dcc.Store(id='selected-start-date', data=None),
            dcc.Store(id='selected-end-date', data=None),
            
            # Main layout with static filter panel
            html.Div([
                # Dynamic content area (chart + summary cards) with static chart type icons
                html.Div([
                    html.Div(id="popup-modal-content", style={
                        'width': '100%'
                    }),
                    
                    # Static chart type icons (never recreated) - positioned to overlay on chart
                    html.Button("📊", id='modal-select-bar-btn', title="Bar Chart", style={
                        'position': 'absolute',
                        'top': '230px',  # Position to overlay on chart area (after cost cards)
                        'right': '20px',
                        'background': BLACK_ALPHA_70,  # Default style - updated by callback
                        'border': 'none',
                        'color': 'white',
                        'width': '32px',
                        'height': '32px',
                        'borderRadius': '50%',
                        'cursor': 'pointer',
                        'fontSize': '14px',
                        'display': 'flex',
                        'alignItems': 'center',
                        'justifyContent': 'center',
                        'transition': 'all 0.2s ease',
                        'boxShadow': f'0 2px 4px {BLACK_ALPHA_30}',
                        'zIndex': '1000'  # High z-index to overlay on chart
                    }),
                    html.Button("📈", id='modal-select-line-btn', title="Line Chart", style={
                        'position': 'absolute',
                        'top': '230px',  
                        'right': '60px',
                        'background': BLACK_ALPHA_70,  # Default style - updated by callback
                        'border': 'none',
                        'color': 'white',
                        'width': '32px',
                        'height': '32px',
                        'borderRadius': '50%',
                        'cursor': 'pointer',
                        'fontSize': '14px',
                        'display': 'flex',
                        'alignItems': 'center',
                        'justifyContent': 'center',
                        'transition': 'all 0.2s ease',
                        'boxShadow': f'0 2px 4px {BLACK_ALPHA_30}',
                        'zIndex': '1000'  # High z-index to overlay on chart
                    })
                ], style={'position': 'relative', 'flex': '1'}),
                
                # Static filter panel (never recreated)
                html.Div([
                    # Card header
                    html.Div([
                        html.Span("⏰", style={'marginRight': '8px', 'fontSize': '14px'}),
                        html.Span("TIME PERIOD", style={'fontSize': '11px', 'fontWeight': '600', 'color': TEXT_SUBTLE, 'textTransform': 'uppercase', 'letterSpacing': '0.05em'})
                    ], style={'marginBottom': '12px'}),
                    
                    # Time Period buttons
                    html.Div([
                        html.Button("6 Months", id='select-6month-btn', style={
                            'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '6px', 'width': '100%'
                        }),
                        html.Button("30 Days", id='select-1month-btn', style={
                            'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '6px', 'width': '100%'
                        }),
                        html.Button("Year to Date", id='select-yeartodate-btn', style={
                            'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '6px', 'width': '100%'
                        }),
                        html.Button("Custom Range", id='select-custom-btn', style={
                            'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '8px', 'width': '100%'
                        })
                    ], id='time-period-row'),
                    
                    # Custom Date Range Panel
                    html.Div([
                        html.Label("Date Range (Start date -> End date)", style={'fontSize': '10px', 'fontWeight': '600', 'color': TEXT_PRIMARY, 'marginBottom': '4px', 'display': 'block'}),
                        dcc.DatePickerRange(
                            id='custom-date-range',
                            display_format='YYYY-MM-DD',
                            with_portal=False,
                            start_date=(datetime.now() - timedelta(days=30)).date(),
                            end_date=datetime.now().date(),
                            start_date_placeholder_text='YYYY-MM-DD',
                            end_date_placeholder_text='YYYY-MM-DD ',
                            style={'width': '100%', 'display': 'flex', 'fontSize': '9px', 'justifyContent': 'center'}
                        ),
                        
                        # Granularity Selection (only for custom dates)
                        html.Div([
                            html.Label("Granularity", style={'fontSize': '10px', 'fontWeight': '600', 'color': TEXT_PRIMARY, 'marginBottom': '4px', 'marginTop': '8px', 'display': 'block'}),
                            html.Div([
                                html.Button("Monthly", id='select-monthly-btn', style={
                                    'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                                    'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                                    'padding': '4px 8px', 'fontSize': '9px', 'cursor': 'pointer', 'width': '48%'
                                }),
                                html.Button("Daily", id='select-daily-btn', style={
                                    'backgroundColor': SURFACE_INTERACTIVE,  # Default style - updated by callback
                                    'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
                                    'padding': '4px 8px', 'fontSize': '9px', 'cursor': 'pointer', 'width': '48%'
                                })
                            ], style={'display': 'flex', 'gap': '4px'})
                        ], id='granularity-row'),
                        
                        # Apply Button (only for custom dates)
                        html.Button("Apply Custom Range", id='apply-all-filters', style={
                            'width': '100%', 'padding': '8px', 'backgroundColor': BUTTON_SECONDARY,
                            'color': TEXT_PRIMARY, 'border': 'none', 'borderRadius': '6px', 'cursor': 'pointer',
                            'fontSize': '11px', 'fontWeight': '600', 'marginTop': '12px'
                        })
                    ], id='custom-date-panel', style={
                        'display': 'none', 'marginBottom': '8px', 'padding': '6px',
                        'backgroundColor': SURFACE_ALPHA_50, 'borderRadius': '4px',
                        'border': f'1px solid {SURFACE_BORDER}',
                        'fontFamily': '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
                    })
                    
                ], id='static-filter-panel', style={
                    'backgroundColor': BG_CARD,
                    'border': f'1px solid {SURFACE_BORDER}', 
                    'borderRadius': '8px',
                    'padding': '12px',
                    'minWidth': '320px',
                    'maxWidth': '360px',
                    'height': 'fit-content',
                    'flex': '0 0 auto',
                    'alignSelf': 'flex-start',
                    'marginTop': '220px'  
                })
                
            ], style={'display': 'flex', 'alignItems': 'flex-start', 'gap': '16px'})
            
        ], style={
            'padding': '16px', 
            'backgroundColor': SURFACE_DARK
        })
    ],
    id="cost-detail-popup",
    size="xl",              
    is_open=False,          # Initially hidden
    backdrop=True,          # Click outside to close
    scrollable=True,        # Allow scrolling if content is long
    style={'zIndex': '1050'} # Ensure it appears above everything
    )
def render_cost_grid(accounts_data):
    print(f"Rendering cost grid for {len(accounts_data)} accounts...")
    
    # Step 1: Get skeleton data immediately
    all_cost_data = get_all_accounts_summary(accounts_data, skeleton_only=True)
    
    # Step 2: Create cards for each account
    account_cards = []
    for account_name, cost_summary in all_cost_data.items():
        card = create_account_card(account_name, cost_summary)
        account_cards.append(card)
    
    print(f"Created {len(account_cards)} skeleton cards")
    
    grid_layout = html.Div([
        # Header section with same alignment as cards
        html.Div([
            html.H1("Cost Monitor - All Accounts Overview", style={
                'fontSize': '24px',
                'fontWeight': '700',
                'color': TEXT_SECONDARY,
                'margin': '0 0 24px 0'
            }),
        ], style={
            'padding': '0 20px',  # Same padding as cards grid
            'marginBottom': '0px'
        }),
        
        # Cards grid (responsive to container width changes)
        html.Div(account_cards, id='cost-cards-container', style={
            'display': 'grid',
            'gridTemplateColumns': 'repeat(auto-fit, minmax(300px, 1fr))',  # Larger responsive grid
            'gap': '20px',
            'width': '100%',
            'padding': '0 20px'
        }),
        
        # Popup modal for detailed view (initially hidden)
        create_detail_popup_modal(),
        
        # Modal-specific data store for selected account
        html.Div([
            dcc.Store(id='modal-selected-account', data=None),
            dcc.Store(id='cost-data-store', data=None),
            dcc.Store(id='apply-trigger', data=None),  # Add apply trigger store
            dcc.Interval(id='cost-load-interval', interval=2000, n_intervals=0, max_intervals=1)
        ], style={'display': 'none'})
    ])
    
    # Return as (content_list, index) to match other render functions
    # Index is 0 since cost grid shows all accounts, no cycling needed
    return [grid_layout], 0

def register_grid_callbacks(app):
    """
    Register callbacks for grid interactions (card clicks, modal handling, progressive loading)
    
    Args:
        app: Dash app instance
    """
    from dash import Input, Output, State, callback_context, ALL, no_update
    
    # Background data loading
    @app.callback(
        Output('cost-data-store', 'data'),
        [Input('cost-load-interval', 'n_intervals')],
        [State('accounts-store', 'data')]
    )
    def load_real_cost_data(n_intervals, accounts_data):
        if n_intervals > 0 and accounts_data and cost_monitor:
            return get_all_accounts_summary(accounts_data, skeleton_only=False)
        return None
    
    # Update cards with real data
    @app.callback(
        Output('cost-cards-container', 'children'),
        [Input('cost-data-store', 'data')]
    )
    def update_cards_with_real_data(real_cost_data):
        if real_cost_data:
            updated_cards = []
            for account_name, cost_summary in real_cost_data.items():
                card = create_account_card(account_name, cost_summary)
                updated_cards.append(card)
            return updated_cards
        return no_update
    
    # NEW: Instant chart type update (updates store only)
    @app.callback(
        Output('selected-chart-type', 'data'),
        [Input('modal-select-bar-btn', 'n_clicks'), Input('modal-select-line-btn', 'n_clicks')],
        prevent_initial_call=True
    )
    def instant_chart_type_update(bar_clicks, line_clicks):
        from dash import callback_context
        ctx = callback_context
        if not ctx.triggered:
            print("🔍 INSTANT CHART: No trigger")
            return no_update
        
        # Determine which button was clicked
        trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
        chart_type = 'bar' if trigger_id == 'modal-select-bar-btn' else 'line'
        
        print(f"🟢 INSTANT CHART: Setting chart type to {chart_type} (triggered by {trigger_id})")
        return chart_type
    
    @app.callback(
        [Output("cost-detail-popup", "is_open"),
         Output("popup-modal-content", "children"),
         Output("popup-modal-title", "children"),
         Output("modal-selected-account", "data")],
        [Input({"type": "account-card", "account": ALL}, "n_clicks"),
         Input('selected-chart-type', 'data'),
         Input('selected-time-period', 'data')],
        [State("cost-detail-popup", "is_open"),
         State("accounts-store", "data"),
         State("modal-selected-account", "data"),
         State('selected-granularity', 'data'),
         State('selected-start-date', 'data'),
         State('selected-end-date', 'data')],
        prevent_initial_call=True
    )
    def handle_modal_interactions(card_clicks, chart_type, time_period, is_open, accounts_data, current_account, current_granularity, current_start_date, current_end_date):
        """Handle card clicks and modal open/close"""
        ctx = callback_context
        
        if not ctx.triggered:
            return False, "", "", None
        
        triggered_id = ctx.triggered[0]['prop_id']
        
        # Handle card clicks to open modal
        if "account-card" in triggered_id:
           
            # Only handle actual clicks, not component updates or recreations
            if not triggered_id or 'n_clicks' not in triggered_id:
                return is_open, no_update, no_update, current_account
            
            # Get the click value to ensure it's a real click (> 0)
            try:
                # Extract the click count from the triggered context
                if ctx.triggered[0]['value'] is None or ctx.triggered[0]['value'] <= 0:
                    return is_open, no_update, no_update, current_account
            except:
                return is_open, no_update, no_update, current_account
                
            # Extract which account was clicked
            import json
            try:
              
                triggered_component = json.loads(triggered_id.split('.')[0])
                clicked_account = triggered_component['account']
                
                # Use stored state or defaults when opening modal
                stored_time_period = time_period or '6month'
                stored_chart_type = chart_type or 'bar'
                
                # Auto-determine granularity based on time period (supervisor's rules)
                if stored_time_period == '1month':
                    granularity_param = 'DAILY'      # 30D always uses daily
                elif stored_time_period == '6month':
                    granularity_param = 'MONTHLY'    # 6M always uses monthly
                elif stored_time_period == 'yeartodate':
                    granularity_param = 'MONTHLY'    # YTD always uses monthly
                elif stored_time_period == 'custom':
                    # Custom dates: use user-selected granularity and custom dates
                    granularity_param = current_granularity or 'MONTHLY'
                    custom_start = current_start_date
                    custom_end = current_end_date
                else:
                    granularity_param = 'MONTHLY'    
                
                # For non-custom periods, no custom dates
                if stored_time_period != 'custom':
                    custom_start = None
                    custom_end = None
                
                # Generate detailed content using stored state
                detailed_content = cost_monitor.render_cost_module(
                    accounts_data=accounts_data,
                    current_index=0,
                    auto_refresh_enabled=False,
                    n_intervals=0,
                    selected_account=clicked_account,
                    triggered_id='grid-card-click',
                    time_period=stored_time_period,
                    chart_type=stored_chart_type,
                    custom_start_date=custom_start,
                    custom_end_date=custom_end,
                    granularity=granularity_param
                )
                
                # Extract account name for modal title
                display_name = clicked_account.split(' (')[0] if ' (' in clicked_account else clicked_account
                modal_title = f"{display_name} - Detailed Cost Analysis"
                
                return True, detailed_content[0], modal_title, clicked_account
                
            except Exception as e:
                return False, f"Error loading details: {str(e)}", "Error", None
        
        # Handle instant updates when modal is already open, BUT exclude custom date period changes
        if current_account and (
            'selected-chart-type' in triggered_id or 
            ('selected-time-period' in triggered_id and time_period != 'custom')
        ):
            # Use current time period from store or parameter
            time_period_to_use = time_period or '6month'
            
            # Auto-determine granularity based on time period (supervisor's rules)
            if time_period_to_use == '1month':
                granularity_param = 'DAILY'      # 30D always uses daily
            elif time_period_to_use == '6month':
                granularity_param = 'MONTHLY'    # 6M always uses monthly  
            elif time_period_to_use == 'yeartodate':
                granularity_param = 'MONTHLY'    # YTD always uses monthly
            elif time_period_to_use == 'custom':
                # Custom dates: use user-selected granularity and custom dates
                granularity_param = current_granularity or 'MONTHLY'
                custom_start = current_start_date
                custom_end = current_end_date
            else:
                granularity_param = 'MONTHLY'    # Default fallback
            
            # For non-custom periods, no custom dates
            if time_period_to_use != 'custom':
                custom_start = None
                custom_end = None
            
            # Regenerate modal content with instant updates
            detailed_content = cost_monitor.render_cost_module(
                accounts_data=accounts_data,
                current_index=0,
                auto_refresh_enabled=False,
                n_intervals=0,
                selected_account=current_account,
                triggered_id='instant-update',
                time_period=time_period_to_use,
                chart_type=chart_type or 'bar',
                custom_start_date=custom_start,
                custom_end_date=custom_end,
                granularity=granularity_param
            )
            
            # Keep modal open with updated content
            display_name = current_account.split(' (')[0] if ' (' in current_account else current_account
            modal_title = f"{display_name} - Detailed Cost Analysis"
            return True, detailed_content[0], modal_title, current_account
        
        # Handle custom range selection - only show panel, don't update chart
        if current_account and 'selected-time-period' in triggered_id and time_period == 'custom':
            # Keep modal open with existing content, don't regenerate chart
            return is_open, no_update, no_update, current_account
        
        return is_open, no_update, no_update, current_account
    
    # Modal-specific callbacks for interactive filters (modified for static filter panel)
    @app.callback(
        [Output('selected-time-period', 'data'), Output('selected-granularity', 'data')],
        [Input('select-6month-btn', 'n_clicks'), 
         Input('select-1month-btn', 'n_clicks'), 
         Input('select-yeartodate-btn', 'n_clicks'), 
         Input('select-custom-btn', 'n_clicks'),
         Input('select-monthly-btn', 'n_clicks'), 
         Input('select-daily-btn', 'n_clicks')],
        [State('selected-time-period', 'data'), State('selected-granularity', 'data')]
    )
    def update_modal_selections(btn6m, btn1m, btnYTD, btnCustom, btnMonthly, btnDaily, current_time, current_granularity):
        from dash import callback_context
        ctx = callback_context
        
        # Initialize defaults if None
        current_time = current_time or '6month'
        current_granularity = current_granularity or 'MONTHLY'
        
        if ctx.triggered:
            trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
            if trigger_id == 'select-6month-btn':
                current_time = '6month'
                current_granularity = 'MONTHLY'  # Auto-set to monthly for 6 months
            elif trigger_id == 'select-1month-btn':
                current_time = '1month'
                current_granularity = 'DAILY'    # Auto-set to daily for 30 days
            elif trigger_id == 'select-yeartodate-btn':
                current_time = 'yeartodate'
                current_granularity = 'MONTHLY'  # Auto-set to monthly for year to date
            elif trigger_id == 'select-custom-btn':
                current_time = 'custom'
                # Keep existing granularity for custom dates
            elif trigger_id == 'select-monthly-btn':
                # Only allow granularity changes for custom dates
                if current_time == 'custom':
                    current_granularity = 'MONTHLY'
            elif trigger_id == 'select-daily-btn':
                # Only allow granularity changes for custom dates
                if current_time == 'custom':
                    current_granularity = 'DAILY'
        
        return current_time, current_granularity
    
    
    
    @app.callback(
        [Output('custom-date-range', 'start_date'), Output('custom-date-range', 'end_date')],
        [Input('selected-start-date', 'data'), Input('selected-end-date', 'data')]
    )
    def update_modal_date_picker(stored_start_date, stored_end_date):
        return stored_start_date, stored_end_date
    
    @app.callback(
        [Output('apply-trigger', 'data'),
         Output('selected-start-date', 'data', allow_duplicate=True), 
         Output('selected-end-date', 'data', allow_duplicate=True),
         Output("popup-modal-content", "children", allow_duplicate=True)],
        [Input('apply-all-filters', 'n_clicks')],
        [State('selected-time-period', 'data'), State('selected-granularity', 'data'),
         State('custom-date-range', 'start_date'), State('custom-date-range', 'end_date'),
         State('modal-selected-account', 'data'), State('accounts-store', 'data'),
         State('selected-chart-type', 'data')],
        prevent_initial_call=True
    )
    def update_modal_cost_chart(apply_clicks, time_period, granularity, custom_start_date, custom_end_date, selected_account, accounts_data, chart_type):
        """Update modal content when Apply button is clicked"""
        from dash import no_update
    
        # Use current chart type or default to 'bar'
        current_chart_type = chart_type or 'bar'
        print(f"🔵 APPLY CALLBACK: Raw chart_type from state: '{chart_type}', Using: '{current_chart_type}'")
        
        # Handle custom date range
        if time_period == 'custom':
            # Comprehensive validation for both date inputs
            try:
                # Check if dates exist and are not None/empty
                if not custom_start_date or not custom_end_date:
                    return no_update, no_update, no_update
                
                # Check if dates are strings (not None, not empty string)
                if not isinstance(custom_start_date, str) or not isinstance(custom_end_date, str):
                    return no_update, no_update, no_update
                
                # Check if dates are complete (exactly 10 characters for YYYY-MM-DD)
                if len(custom_start_date.strip()) != 10 or len(custom_end_date.strip()) != 10:
                    return no_update, no_update, no_update
                
                # Check if dates contain only valid characters (digits and dashes)
                import re
                if not re.match(r'^\d{4}-\d{2}-\d{2}$', custom_start_date.strip()) or not re.match(r'^\d{4}-\d{2}-\d{2}$', custom_end_date.strip()):
                    return no_update, no_update, no_update
                
                # Try to parse dates to ensure they're valid
                from datetime import datetime
                start_parsed = datetime.strptime(custom_start_date.strip(), '%Y-%m-%d')
                end_parsed = datetime.strptime(custom_end_date.strip(), '%Y-%m-%d')
                
                # Check if start date is before end date
                if start_parsed >= end_parsed:
                    return no_update, no_update, no_update
                
                # If we reach here, dates are completely valid
                # Generate content directly instead of using trigger system
                trigger_data = {
                    'time_period': time_period,
                    'chart_type': current_chart_type,
                    'custom_start_date': custom_start_date,
                    'custom_end_date': custom_end_date,
                    'granularity': granularity,
                    'selected_account': selected_account
                }
                
                # Generate modal content directly
                content, _ = cost_monitor.render_cost_module(
                    accounts_data, 0, False, 0,
                    selected_account, 'modal-apply-update',
                    time_period, current_chart_type,
                    custom_start_date, custom_end_date,
                    granularity if granularity else 'MONTHLY'
                )
                
                print(f"✅ APPLY CALLBACK: Generated {current_chart_type} chart content with custom dates")
                return trigger_data, custom_start_date, custom_end_date, content
                
            except Exception as e:
                # Any error during validation or processing - don't update
                print(f"Modal date validation error: {e}")
                return no_update, no_update, no_update, no_update
        
        # If not custom time period, apply button should not be visible/clickable
        # Return no_update for all outputs
        return no_update, no_update, no_update, no_update
    
 
    
    # NEW: Static filter panel and chart icon style updates based on store values
    @app.callback(
        [Output('select-6month-btn', 'style'), Output('select-1month-btn', 'style'), Output('select-yeartodate-btn', 'style'), Output('select-custom-btn', 'style'),
         Output('select-monthly-btn', 'style'), Output('select-daily-btn', 'style'),
         Output('custom-date-panel', 'style'),
         Output('modal-select-bar-btn', 'style'), Output('modal-select-line-btn', 'style')],
        [Input('selected-time-period', 'data'), Input('selected-granularity', 'data'), Input('selected-chart-type', 'data')]
    )
    def update_static_filter_styles(current_time_period, current_granularity, current_chart_type):
        """Update static filter panel button styles based on store values"""
        
        # Initialize with defaults if None
        current_time_period = current_time_period or '6month'
        current_granularity = current_granularity or 'MONTHLY'
        current_chart_type = current_chart_type or 'bar'
        
        # Base button styles
        inactive_style = {
            'backgroundColor': SURFACE_INTERACTIVE,
            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '6px', 'width': '100%'
        }
        active_style = {
            'backgroundColor': PRIMARY,
            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
            'padding': '6px 12px', 'fontSize': '11px', 'cursor': 'pointer', 'marginBottom': '6px', 'width': '100%'
        }
        
        # Granularity button styles
        granularity_inactive = {
            'backgroundColor': SURFACE_INTERACTIVE,
            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
            'padding': '4px 8px', 'fontSize': '9px', 'cursor': 'pointer', 'width': '48%'
        }
        granularity_active = {
            'backgroundColor': PRIMARY,
            'color': TEXT_PRIMARY, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '4px',
            'padding': '4px 8px', 'fontSize': '9px', 'cursor': 'pointer', 'width': '48%'
        }
        
        # Chart type icon styles
        chart_icon_inactive = {
            'position': 'absolute',
            'top': '15px',
            'background': BLACK_ALPHA_70,
            'border': 'none',
            'color': TEXT_PRIMARY,
            'width': '32px',
            'height': '32px',
            'borderRadius': '50%',
            'cursor': 'pointer',
            'fontSize': '14px',
            'display': 'flex',
            'alignItems': 'center',
            'justifyContent': 'center',
            'transition': 'all 0.2s ease',
            'boxShadow': f'0 2px 4px {BLACK_ALPHA_30}',
            'zIndex': '10'
        }
        chart_icon_active = {
            'position': 'absolute',
            'top': '15px',
            'background': PRIMARY,
            'border': 'none',
            'color': TEXT_PRIMARY,
            'width': '32px',
            'height': '32px',
            'borderRadius': '50%',
            'cursor': 'pointer',
            'fontSize': '14px',
            'display': 'flex',
            'alignItems': 'center',
            'justifyContent': 'center',
            'transition': 'all 0.2s ease',
            'boxShadow': f'0 2px 4px {BLACK_ALPHA_30}',
            'zIndex': '10'
        }
        
        # Set time period button styles
        style_6m = active_style.copy() if current_time_period == '6month' else inactive_style.copy()
        style_1m = active_style.copy() if current_time_period == '1month' else inactive_style.copy()
        style_ytd = active_style.copy() if current_time_period == 'yeartodate' else inactive_style.copy()
        style_custom = active_style.copy() if current_time_period == 'custom' else inactive_style.copy()
        
        # Adjust marginBottom for custom button
        style_custom['marginBottom'] = '8px'
        
        # Set granularity button styles
        style_monthly = granularity_active.copy() if current_granularity == 'MONTHLY' else granularity_inactive.copy()
        style_daily = granularity_active.copy() if current_granularity == 'DAILY' else granularity_inactive.copy()
        
        # Custom date panel visibility
        custom_panel_style = {
            'marginBottom': '8px', 'padding': '6px',
            'backgroundColor': SURFACE_ALPHA_50, 'borderRadius': '4px',
            'border': f'1px solid {SURFACE_BORDER}'
        }
        
        # Show custom date panel only if custom period is selected
        if current_time_period == 'custom':
            custom_panel_style['display'] = 'block'
        else:
            custom_panel_style['display'] = 'none'
        
        # Set chart type icon styles
        style_bar_icon = chart_icon_active.copy() if current_chart_type == 'bar' else chart_icon_inactive.copy()
        style_line_icon = chart_icon_active.copy() if current_chart_type == 'line' else chart_icon_inactive.copy()
        
        # Set specific positions to overlay on chart area
        style_bar_icon['top'] = '230px'
        style_bar_icon['right'] = '20px'
        style_bar_icon['zIndex'] = '1000'
        style_line_icon['top'] = '230px'
        style_line_icon['right'] = '60px'
        style_line_icon['zIndex'] = '1000'
        
        return style_6m, style_1m, style_ytd, style_custom, style_monthly, style_daily, custom_panel_style, style_bar_icon, style_line_icon

