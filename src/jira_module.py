from dash import dcc, html
from colors import *
import plotly.graph_objs as go
import pandas as pd
import jira_calculate
    
def create_skeleton_sprint_card(sprint):
    """Create loading skeleton card for sprint"""
    return html.Div([
        # Header with shimmer
        html.Div([
            html.H4(f"{str(sprint.get('sprint_name', 'Unknown'))}", style={
                'fontSize': '16px',
                'fontWeight': '600',
                'color': WARNING,
                'margin': '0 0 4px 0',
                'textAlign': 'center'
            }),
            html.Div("Loading sprint dates...", style={
                'fontSize': '12px',
                'fontWeight': '500',
                'color': TEXT_MUTED,
                'textAlign': 'center',
                'marginBottom': '8px'
            }),
            html.Div("Issues Remaining: Loading...", style={
                'fontSize': '12px',
                'fontWeight': '500',
                'color': TEXT_MUTED, 
                'textAlign': 'center',
                'marginBottom': '12px'
            })
        ]),
        
        
        html.Div(style={
            'height': '350px',
            'background': f'linear-gradient(90deg, {SURFACE_INTERACTIVE} 25%, {SURFACE_BORDER} 50%, {SURFACE_INTERACTIVE} 75%)',
            'backgroundSize': '200% 100%',
            'borderRadius': '4px',
            'marginTop': '4px'
        })
        
    ], style={
        'backgroundColor': BG_CARD,
        'border': f'1px solid {SURFACE_BORDER}',
        'borderRadius': '8px',
        'padding': '20px',
        'width': '100%',
        'minHeight': '420px'
    })

def render_jira_grid():
    """Render JIRA burndown grid - Uses Business Layer with S3 (NO API CALLS)"""
    try:
        # Step 1: Get active sprints from Business Layer
        active_sprints = jira_calculate.get_all_active_sprints()
    
        if not active_sprints:
            return [html.Div([
                html.H2("No Active Sprints Found", style={'color': TEXT_MUTED}),
                html.P("There are currently no active sprints across all boards.")
            ])], 0
        
        # Step 2: Get burndown data for each sprint from Business Layer
        chart_cards = []
        for sprint_meta in active_sprints:
            sprint_id = sprint_meta['sprint_id']
            
            # Get complete burndown data from Business Layer 
            burndown_data = jira_calculate.get_sprint_burndown(sprint_id)
            
            if burndown_data['status'] == 'success':
                # Create chart card
                real_card = create_sprint_chart_grid_card(burndown_data)
            else:
                # Show error card
                real_card = create_error_card_v2(sprint_meta, burndown_data.get('message', 'Failed to load'))
            
            chart_cards.append(real_card)
        
        
        grid_layout = html.Div([
            
            html.Div([
                html.H1("JIRA Sprint Dashboard", style={
                    'fontSize': '24px',
                    'fontWeight': '700',
                    'color': TEXT_PRIMARY,
                    'margin': '0 0 8px 0'
                }),
                html.P("Burndown Chart Monitoring using S3 Parquet files", 
                      style={'fontSize': '14px', 'fontWeight': '500', 'color': TEXT_MUTED, 'margin': '0'})
            ], style={'marginBottom': '8px'}),
            
            
            html.Div(chart_cards, id='jira-charts-container', style={
                'display': 'grid', 
                'gridTemplateColumns': 'repeat(2, 1fr)',
                'gap': '24px',
                'width': '100%'
            })
            
        ], style={
            'backgroundColor': BG_MAIN,
            'padding': '24px',
            'minHeight': '100vh',
            'width': '100%'
        })
        print(f"Displaying {len(chart_cards)} Sprint Burndown Charts")
        return [grid_layout], 0
        
    except Exception as e:
        return [html.Div([
            html.H2("Error Loading JIRA Dashboard", style={'color': ERROR}),
            html.P(f"Error: {str(e)}", style={'color': TEXT_MUTED})
        ])], 0

def create_sprint_chart_grid_card(burndown_data):
    """
    Create chart card from Business Layer data (simplified production version)
    
    Args:
        burndown_data: Dict from jira_calculate.get_sprint_burndown()
    """
    chart_data = burndown_data['chart_data']
    x_axis = chart_data['x_axis']
    x_positions = chart_data['x_positions']
    actual_line = chart_data['actual_line']
    ideal_line = chart_data['ideal_line']
    is_overdue = chart_data.get('is_overdue', False)
    
    sprint_name = burndown_data['sprint_name']
    project_name = burndown_data['project_name']
    sprint_start_date = burndown_data['sprint_start_date']
    sprint_end_date = burndown_data['sprint_end_date']
    sprint_complete_date = burndown_data.get('sprint_complete_date')
    final_scope = burndown_data['final_scope']
    
    # Format dates (handle NaT from Parquet) - use ISO format for safety
    try:
        if pd.notna(sprint_start_date) and sprint_start_date:
            start_date_str = pd.to_datetime(sprint_start_date).strftime('%b %d')
        else:
            start_date_str = 'N/A'
    except:
        start_date_str = 'N/A'

    # Determine date display logic for active sprints with colors
    try:
        if is_overdue:
            end_date_str = pd.to_datetime(sprint_end_date).strftime('%b %d') + ' (Overdue)'
            end_date_color = '#FF4444'  #
        elif pd.notna(sprint_complete_date) and sprint_complete_date:
            end_date_str = pd.to_datetime(sprint_complete_date).strftime('%b %d') + ' (Finished)'
            end_date_color = '#44AA44'  
        elif pd.notna(sprint_end_date) and sprint_end_date:
            end_date_str = pd.to_datetime(sprint_end_date).strftime('%b %d') + ' (Planned)'
            end_date_color = '#FFFFFF'  
        else:
            end_date_str = 'N/A'
            end_date_color = '#CCCCCC'  
    except:
        end_date_str = 'N/A'
        end_date_color = '#CCCCCC'  
    
    # Create Plotly chart
    fig = go.Figure()
    
    # Ideal line
    fig.add_trace(go.Scatter(
        x=list(range(len(x_axis))),
        y=ideal_line,
        mode='lines',
        name='Target',
        line=dict(color="#FFFFFF", width=2, dash='dot'),
        showlegend=False,
        hoverinfo='skip'
    ))
    
    # Actual line
    fig.add_trace(go.Scatter(
        x=x_positions,
        y=actual_line,
        mode='lines',
        name='Actual',
        line=dict(color='#e74c3c', width=3),
        showlegend=False,
        hoverinfo='skip'
    ))
    
    # Layout
    fig.update_layout(
        height=350,
        margin={'t': 40, 'b': 70, 'l': 70, 'r': 30},
        showlegend=False,
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        font_size=11,
        font_color='white',
        xaxis_title="Sprint Timeframe",
        yaxis_title="Issues Count",
        xaxis_title_font_size=12,
        yaxis_title_font_size=12
    )
    
    fig.update_xaxes(
        tickmode='array',
        tickvals=list(range(len(x_axis))),
        ticktext=x_axis,
        tickfont_size=10,
        tickfont_color='white',
        showgrid=True,
        gridwidth=1,
        gridcolor='rgba(255,255,255,0.1)',
        tickangle=45
    )
    
    fig.update_yaxes(
        tickfont_size=10,
        tickfont_color='white',
        showgrid=True,
        gridwidth=1,
        gridcolor='rgba(255,255,255,0.1)'
    )
    
    return html.Div([
        html.Div([
            html.H4(f"{project_name} - {sprint_name}", style={
                'fontSize': '16px',
                'fontWeight': '600',
                'color': WARNING,
                'margin': '0 0 4px 0',
                'textAlign': 'center'
            }),
            html.Div(f"{start_date_str} - {end_date_str}", style={
                'fontSize': '12px',
                'fontWeight': '500',
                'color': end_date_color,
                'textAlign': 'center',
                'marginBottom': '8px'
            }),
            html.Div([
                html.Span(f"Issues Remaining: {final_scope}", style={
                    'fontSize': '12px',
                    'fontWeight': '500',
                    'color': TEXT_MUTED,
                    'textAlign': 'center'
                })
            ])
        ], style={'marginBottom': '12px'}),
        
        dcc.Graph(
            figure=fig,
            config={'displayModeBar': False, 'responsive': True},
            style={'height': '350px', 'width': '100%'}
        )
        
    ], style={
        'backgroundColor': BG_CARD,
        'border': f'1px solid {SURFACE_BORDER}',
        'borderRadius': '8px',
        'padding': '20px',
        'width': '100%',
        'minHeight': '420px'
    })


def create_error_card_v2(sprint_meta, error_message):
    """Create error card for failed sprint (v2 - simplified)"""
    return html.Div([
        html.H4(f"Sprint {sprint_meta['sprint_id']}: {sprint_meta['sprint_name']}", style={
            'fontSize': '18px',
            'fontWeight': '600',
            'color': TEXT_PRIMARY,
            'margin': '0 0 16px 0'
        }),
        html.Div(f"ERROR: {error_message}", style={
            'fontSize': '14px',
            'fontWeight': '500',
            'color': ERROR,
            'textAlign': 'center',
            'padding': '40px 20px'
        })
    ], style={
        'backgroundColor': BG_CARD,
        'border': f'1px solid {ERROR}',
        'borderRadius': '8px',
        'padding': '24px',
        'width': '100%',
        'minHeight': '200px',
        'display': 'flex',
        'flexDirection': 'column',
        'justifyContent': 'center'
    })


def register_jira_callbacks(app):
    """
    MODIFIED: Callbacks for JIRA grid (progressive loading DISABLED)
    
    Since data is now read from Parquet with all information immediately available,
    progressive loading is no longer necessary..
    """
    pass


