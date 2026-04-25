import boto3
import json
import os
from typing import Dict
from dash import html, dcc
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import plotly.express as px
import pandas as pd
from colors import *
from portfolio_demo import PORTFOLIO_OFFLINE_MODE, get_demo_account_records, get_demo_cost_data


class CostMonitor:
    def __init__(self, app=None):
        self.accounts = {}
        self.session_cache = {}
        self.app = app
        self.load_accounts_from_config()
        # Note: callbacks are registered by cost_grid.py, not here
        
    def load_accounts_from_config(self):
        """Load AWS accounts from config file"""
        if PORTFOLIO_OFFLINE_MODE:
            self.accounts = {}
            for account in get_demo_account_records():
                for region in account.get('regions', []):
                    self.add_account(account['name'], 'demo-access-key', 'demo-secret-key', region)
            print(f"[Portfolio Mode] Cost Monitor loaded {len(self.accounts)} demo accounts")
            print(f"[Portfolio Mode] Final account list: {list(self.accounts.keys())}")
            return

        config_file = 'aws_accounts_config.json'
        try:
            if os.path.exists(config_file):
                with open(config_file, 'r') as f:
                    config = json.load(f)
                    for account in config.get('accounts', []):
                        # Handle both single region (backward compatibility) and multiple regions
                        if 'regions' in account:
                            regions = account['regions']
                        elif 'region' in account:
                            regions = [account['region']]
                        else:
                            regions = []  # Default region
                        
                        # Create separate entries for each region
                        for region in regions:
                            self.add_account(
                                account['name'],
                                account['access_key'],
                                account['secret_key'],
                                region
                            )
                print(f"✅ Cost Monitor loaded {len(self.accounts)} account-region combinations from {config_file}")
                print(f"📊 Final account list: {list(self.accounts.keys())}")
            else:
                print(f"⚠️ Config file {config_file} not found for Cost Monitor.")
        except Exception as e:
            print(f"❌ Error loading config file for Cost Monitor: {str(e)}")
        
          
    def add_account(self, account_name: str, access_key: str, secret_key: str, region: str = 'us-east-1'):
        """Add AWS account credentials"""
        self.accounts[account_name] = {
            'access_key': access_key,
            'secret_key': secret_key,
            'region': region
        }

    def get_cost_explorer_client(self, account_name: str):
        """Get CE client for specific account"""
        # Extract base account name without region
        base_account_name = account_name.split(' (')[0] if ' (' in account_name else account_name
        
        if base_account_name not in self.accounts:
            raise ValueError(f"Account {base_account_name} not found")
        
        if base_account_name not in self.session_cache:
            account = self.accounts[base_account_name]
            
            print(f"Creating AWS session for {base_account_name}...")
            session = boto3.Session(
                aws_access_key_id=account['access_key'],
                aws_secret_access_key=account['secret_key'],
                region_name='us-east-1'  
            )
            
            self.session_cache[base_account_name] = session
        
        return self.session_cache[base_account_name].client('ce')

    def get_cost_data(self, account_name: str, time_period: str = '6month', custom_start_date: str = None, custom_end_date: str = None, granularity: str = 'MONTHLY', grid_view: bool = False) -> Dict:
        """Get cost data with configurable time period"""
        if PORTFOLIO_OFFLINE_MODE:
            return get_demo_cost_data(account_name, time_period, custom_start_date, custom_end_date, granularity, grid_view)

        try:
           
            base_account_name = account_name.split(' (')[0] if ' (' in account_name else account_name
            
           
            if base_account_name not in self.accounts:
                raise ValueError(f"Account {base_account_name} not found")
            
            ce_client = self.get_cost_explorer_client(base_account_name)
            
            
            now = datetime.now()

            # Auto-select granularity based on time period (only for preset periods)
            if time_period == '6month':
                granularity = 'MONTHLY'  # Force monthly for 6 months
            elif time_period == '1month':
                granularity = 'DAILY'    # Force daily for 30 days
            elif time_period == 'yeartodate':
                granularity = 'MONTHLY'
            # For 'custom', use the passed granularity parameter

            if time_period == 'custom':
                # Custom date range
                if not custom_start_date or not custom_end_date:
                    raise ValueError("Custom date range requires both start and end dates")
                
                # Parse custom dates
                start_date = datetime.strptime(custom_start_date, '%Y-%m-%d')
                end_date = datetime.strptime(custom_end_date, '%Y-%m-%d')
                
                # Validate date range
                if start_date >= end_date:
                    raise ValueError("Start date must be before end date")
                
                # Calculate date range span for display (before adding day)
                date_span = (end_date - start_date).days + 1  # +1 to include end date in count
                
                # Make end date inclusive by adding one day for AWS API
                end_date = end_date + timedelta(days=1)
                
                period_label = f"Custom Range ({date_span} days)"
                if granularity == 'DAILY':
                    chart_title = f"Custom Range: {start_date.strftime('%m/%d')} - {end_date.strftime('%m/%d/%Y')}"
                else:
                    chart_title = f"Custom Range: {start_date.strftime('%m/%Y')} - {end_date.strftime('%m/%Y')}"
                    
            elif time_period == '1month':
                # Current month only
                start_date = now - timedelta(days=30)
                end_date = now
                period_label = "Last 30 days"
                chart_title = "Last 30 days"
            elif time_period == 'yeartodate':
                # Year to date: January 1st of current year to now
                start_date = now.replace(month=1, day=1)
                end_date = now
                period_label = "Year to Date"
                chart_title = "Year to Date Cost Breakdown"
            else:
                # Default: 6 months to date (current month + 5 previous months)
                start_date = now.replace(day=1) - relativedelta(months=5)
                
                if grid_view:
                    # Show complete months only to avoid misleading trends
                    end_date = now.replace(day=1) - timedelta(days=1)  # Last day of previous month
                else:
                    # Show up to today with current month indicator
                    end_date = now
                    
                period_label = "6-Month"
                chart_title = "6 Month Cost Breakdown"
                
               
            start_date_str = start_date.strftime('%Y-%m-%d')
            end_date_str = end_date.strftime('%Y-%m-%d')

            
            
            total_cost_response = ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': start_date_str,
                    'End': end_date_str
                },
                Granularity=granularity,
                Metrics=['BlendedCost']
            )
            
           
           
            
            total_cost = 0.0
            monthly_data = []
            actual_months = 0
            
            if total_cost_response.get('ResultsByTime'):
                for result in total_cost_response['ResultsByTime']:
                    cost_data = result.get('Total', {}).get('BlendedCost', {})
                    amount = 0.0
                    if cost_data.get('Amount'):
                        amount = float(cost_data['Amount'])
                        total_cost += amount
                    
                    actual_months += 1
                    
                    # Extract monthly data for chart
                    time_period_data = result.get('TimePeriod', {})
                    month_start = time_period_data.get('Start', '')
                    
                    if month_start:
                        # Format date based on granularity (now independent of time period)
                        if granularity == 'DAILY':
                            # Daily granularity: show date as "Jul 15"
                            formatted_date = datetime.strptime(month_start, '%Y-%m-%d').strftime('%b %d')
                        else:
                            # Monthly granularity: show as "2025-07"
                            formatted_date = datetime.strptime(month_start, '%Y-%m-%d').strftime('%Y-%m')
                        
                       
                       
                        
                        monthly_data.append({
                            'date': formatted_date,
                            'amount': amount
                        })

            # Calculate average
            average_cost = total_cost / actual_months if actual_months > 0 else 0.0
            
            # Build result based on time period
            if time_period == 'custom':
                # For custom date range
                result = {
                    'status': 'success',
                    'account': account_name,
                    'message': f'{period_label}: ${total_cost:.2f}',
                    'total_cost': total_cost,
                    'average_cost': average_cost,
                    'period': f"{start_date_str} to {end_date_str}",
                    'period_type': 'custom',
                    'chart_title': f"{account_name} - {chart_title}",
                    'currency': 'USD',
                    'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'monthly_data': monthly_data,
                    'actual_months': actual_months,
                    'granularity': granularity,
                    'date_span_days': date_span
                }
            elif time_period == '1month':
                # For 1-month view, use average like 6-month view
                result = {
                    'status': 'success',
                    'account': account_name,
                    'message': f'Last 30 Days: ${total_cost:.2f}',
                    'total_cost': total_cost,
                    'average_cost': average_cost,
                    'period': f"{start_date_str} to {end_date_str}",
                    'period_type': '1month',
                    'chart_title': f"{account_name} - {chart_title}",
                    'currency': 'USD',
                    'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'monthly_data': monthly_data,
                    'actual_months': actual_months,
                    'granularity': granularity
                }
            elif time_period == 'yeartodate':
                # For year-to-date view
                result = {
                    'status': 'success',
                    'account': account_name,
                    'message': f'Year to Date: ${total_cost:.2f}',
                    'total_cost': total_cost,
                    'average_cost': average_cost,
                    'period': f"{start_date_str} to {end_date_str}",
                    'period_type': 'yeartodate',
                    'chart_title': f"{account_name} - {chart_title}",
                    'currency': 'USD',
                    'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'monthly_data': monthly_data,
                    'actual_months': actual_months,
                    'granularity': granularity
                }
            else:
                # For 6-month view
                result = {
                    'status': 'success',
                    'account': account_name,
                    'message': f'6-Month Total: ${total_cost:.2f}',
                    'total_cost': total_cost,
                    'average_cost': average_cost,
                    'period': f"{start_date_str} to {end_date_str}",
                    'period_type': '6month',
                    'chart_title': f"{account_name} - {chart_title}",
                    'currency': 'USD',
                    'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'monthly_data': monthly_data,
                    'actual_months': actual_months,
                    'granularity': granularity
                }
            
            return result
            
        except Exception as e:
            print(f"❌ Error fetching cost data for {account_name}: {str(e)}")
            return {
                'status': 'error',
                'account': account_name,
                'message': f'Error: {str(e)}',
                'error': str(e),
                'total_cost': 0.0,
                'average_cost': 0.0,
                'currency': 'USD',
                'monthly_data': [],
                'actual_months': 0
            }

    def get_unique_account_names(self, accounts_data):
        """Extract unique account names without region part / suffix"""
        unique_accounts = []
        seen_accounts = set()
        
        for account_key in accounts_data:
            if '(' in account_key:
                base_account = account_key.split(' (')[0]
            else:
                base_account = account_key

            if base_account not in seen_accounts:
                unique_accounts.append(base_account)
                seen_accounts.add(base_account)
        
        return unique_accounts
    
    def find_account_with_region(self, accounts_data, base_account_name):
        """Find account key with region suffix for a given base account name"""
        for account_key in accounts_data.keys():
            if account_key.startswith(base_account_name + ' ('):
                return account_key
        return base_account_name

    def create_chart_figure(self, df, chart_title, chart_type='bar', period_type='6month'):
        """Create chart figure based on chart type with current month highlighting"""
        
        if (period_type == '6month' or period_type == 'yeartodate') and len(df) > 0:
            # Last row in data frame is current month (incomplete)
            df = df.copy()
            if period_type == '6month':
                df['color'] = CHART_6_MONTH  
            else:  # yeartodate
                df['color'] = CHART_6_MONTH 
            df.loc[df.index[-1], 'color'] = WARNING  # Orange for current month
            
            if chart_type == 'line':
                # Create line chart
                fig = px.line(
                    df, 
                    x='date', 
                    y='amount',
                    title=chart_title,
                    labels={'date': 'Period', 'amount': 'Cost (USD)'},
                    hover_data={'amount': ':$.2f'},
                    markers=True  # Add markers to line chart
                )
            else:  # Default to bar chart
                # Create bar chart with color column
                fig = px.bar(
                    df, 
                    x='date', 
                    y='amount',
                    color='color',
                    title=chart_title,
                    labels={'date': 'Period', 'amount': 'Cost (USD)'},
                    text='amount',
                    hover_data={'amount': ':$.2f'},
                    color_discrete_map='identity'  # Use actual color values
                )
        else:
            
            if chart_type == 'line':
                # Create line chart
                fig = px.line(
                    df, 
                    x='date', 
                    y='amount',
                    title=chart_title,
                    labels={'date': 'Period', 'amount': 'Cost (USD)'},
                    hover_data={'amount': ':$.2f'},
                    markers=True  # Add markers to line chart
                )
            else:  # Default to bar chart
                # Create bar chart
                fig = px.bar(
                    df, 
                    x='date', 
                    y='amount',
                    title=chart_title,
                    labels={'date': 'Period', 'amount': 'Cost (USD)'},
                    text='amount',
                    hover_data={'amount': ':$.2f'}
                )
        
        return fig

    def create_cost_visualisation(self, cost_data, chart_type='bar'):
        """Create cost chart with time period dropdown - works with unified get_cost_data"""

        # Check if we have valid data
        if cost_data.get('status') != 'success':
            return html.Div(
                f"Error: {cost_data.get('message', 'Unknown error')}", 
                style={
                    'textAlign': 'center', 
                    'padding': '40px', 
                    'color': ERROR,
                    'fontSize': '14px'
                }
            )
        
        if not cost_data.get('monthly_data'):
            return html.Div(
                "No monthly data available for chart", 
                style={
                    'textAlign': 'center', 
                    'padding': '40px', 
                    'color': ERROR,
                    'fontSize': '14px'
                }
            )
        
        # Prepare data for plotting
        monthly_data = cost_data['monthly_data']
        
        if len(monthly_data) == 0:
            return html.Div(
                "Monthly data is empty", 
                style={
                    'textAlign': 'center', 
                    'padding': '40px', 
                    'color': ERROR,
                    'fontSize': '14px'
                }
            )
        
        # Convert to DataFrame for Plotly
        df = pd.DataFrame(monthly_data)
        
        # Get chart title from cost_data (set by get_cost_data based on time period)
        chart_title = cost_data.get('chart_title', f"{cost_data['account']} - Cost Breakdown")
        
        # Create chart using helper function
        period_type = cost_data.get('period_type', '6month')
        fig = self.create_chart_figure(df, chart_title, chart_type, period_type)
        
        # Styling for dark theme
        fig.update_layout(
            plot_bgcolor=BG_CARD,
            paper_bgcolor=BG_CARD,
            font_color=TEXT_SECONDARY,
            title_font_color=TEXT_SECONDARY
        )
        
        # Customize chart appearance - color based on time period
        #all blue colors
        if period_type == 'custom':
            chart_color = CHART_6_MONTH 
        elif period_type == '1month':
            chart_color = CHART_6_MONTH 
        elif period_type == 'yeartodate':
            chart_color = CHART_6_MONTH 
        else:
            chart_color = CHART_6_MONTH  
        
        if chart_type == 'line':
            # Line chart styling
            if period_type == '6month' or period_type == 'yeartodate':
                # For 6-month and year-to-date line charts, highlight current month marker
                fig.update_traces(
                    line_color=chart_color,
                    line_width=3,
                    marker_color=chart_color,
                    marker_size=8,
                    hovertemplate='<b>%{x}</b><br>Cost: $%{y:.2f}<extra></extra>'
                )
                # Highlight last point (current month) in orange
                if len(df) > 0:
                    fig.add_scatter(
                        x=[df.iloc[-1]['date']],
                        y=[df.iloc[-1]['amount']],
                        mode='markers',
                        marker=dict(color=WARNING, size=10),
                        showlegend=False,
                        hovertemplate='<b>%{x}</b><br>Cost: $%{y:.2f} (Current Month)<extra></extra>'
                    )
            else:
                fig.update_traces(
                    line_color=chart_color,
                    line_width=3,
                    marker_color=chart_color,
                    marker_size=8,
                    hovertemplate='<b>%{x}</b><br>Cost: $%{y:.2f}<extra></extra>'
                )
        else:
            # Bar chart styling (default)
            if period_type == '6month' or period_type == 'yeartodate':
                # Colors already set in create_chart_figure for 6-month and year-to-date bar charts
                fig.update_traces(
                    texttemplate='$%{text:.0f}',
                    textposition='outside',
                    textfont_size=11,
                    hovertemplate='<b>%{x}</b><br>Cost: $%{y:.2f}<extra></extra>'
                )
            else:
                # Single color for 1-month view
                fig.update_traces(
                    marker_color=chart_color,
                    texttemplate='$%{text:.0f}',
                    textposition='outside',
                    textfont_size=11,
                    hovertemplate='<b>%{x}</b><br>Cost: $%{y:.2f}<extra></extra>'
                )
        
        # Add red horizontal line for average cost
        average_cost = cost_data.get('average_cost', 0)
        if average_cost > 0:
            fig.add_hline(
                y=average_cost,
                line_dash="solid",
                line_color=ERROR,  # Red color
                line_width=2,
                annotation_text=f"Average: ${average_cost:.2f}",
                annotation_position="top right",
                annotation_font_size=12,
                annotation_font_color=TEXT_PRIMARY,
                annotation_bgcolor="rgba(239, 68, 68, 0.9)",
                annotation_bordercolor=ERROR,
                annotation_borderwidth=1
            )
        
        # Layout customization - FIXED SIZING
        fig.update_layout(
            title={
                'text': chart_title,
                'x': 0.5,
                'xanchor': 'center',
                'font': {'size': 16}
            },
            xaxis_title="Period",
            yaxis_title="Cost (USD)",
            height=500,
            margin={'t': 60, 'b': 120, 'l': 50, 'r': 30},  # ← Reduced margins for compact modal
            showlegend=False
        )
        
        # Add different annotations based on time period - MOVED HIGHER
        if period_type == 'custom':
            granularity = cost_data.get('granularity', 'MONTHLY')
            total = cost_data.get('total_cost', 0)
            average = cost_data.get('average_cost', 0)
            if granularity == 'DAILY':
                annotation_text = f"Total: ${total:.2f} | Average: ${average:.2f}/day"
            else:
                annotation_text = f"Total: ${total:.2f} | Average: ${average:.2f}/period"
        elif period_type == '1month':
            annotation_text = f"Total: ${cost_data['total_cost']:.2f} | Average: ${cost_data['average_cost']:.2f}/day"
        elif period_type == 'yeartodate':
            annotation_text = f"Total: ${cost_data['total_cost']:.2f} | Average: ${cost_data['average_cost']:.2f}/month"
        else:
            # Use unified keys
            total = cost_data.get('total_cost', 0)
            average = cost_data.get('average_cost', 0)
            annotation_text = f"Total: ${total:.2f} | Average: ${average:.2f}/month"
        
        # Adjust annotation position based on period type
        annotation_y_position = -0.30 if period_type == '1month' else -0.25
        
        fig.add_annotation(
            text=annotation_text,
            xref="paper", yref="paper",
            x=0.5, y=annotation_y_position,  # Lower position for 30-day charts
            xanchor='center',
            showarrow=False,
            font=dict(size=10, color=TEXT_PRIMARY)
        )
        
        # Add legend below annotations at bottom of chart
        if period_type == '6month' or period_type == 'yeartodate':
            # 6-month and year-to-date legend with current month indication
            if chart_type == 'line':
                legend_text = f"<span style='color:{chart_color}'>●</span> Complete Months  <span style='color:{WARNING}'>●</span> Current Month  <span style='color:{ERROR}'>─</span> Average"
            else:
                legend_text = f"<span style='color:{chart_color}'>■</span> Complete Months  <span style='color:{WARNING}'>■</span> Current Month  <span style='color:{ERROR}'>─</span> Average"
        elif period_type == 'custom':
            # Custom range legend
            granularity = cost_data.get('granularity', 'MONTHLY')
            period_name = "Days" if granularity == 'DAILY' else "Periods"
            if chart_type == 'line':
                legend_text = f"<span style='color:{chart_color}'>●</span> {period_name}  <span style='color:{ERROR}'>─</span> Average"
            else:
                legend_text = f"<span style='color:{chart_color}'>■</span> {period_name}  <span style='color:{ERROR}'>─</span> Average"
        else:
            # 1-month legend (unchanged)
            if chart_type == 'line':
                legend_text = f"<span style='color:{chart_color}'>●</span> Cost  <span style='color:{ERROR}'>─</span> Average"
            else:
                legend_text = f"<span style='color:{chart_color}'>■</span> Cost  <span style='color:{ERROR}'>─</span> Average"
        
        # Use same adjusted position for legend (slightly below the main annotation)
        legend_y_position = -0.30 if period_type == '1month' else -0.30
        
        fig.add_annotation(
            text=legend_text,
            xref="paper", yref="paper",
            x=0.5, y=legend_y_position,  # Below annotations at bottom center
            xanchor='center',
            yanchor='top',
            showarrow=False,
            font=dict(size=10, color=TEXT_SECONDARY)
            
        )
        
        
        
        return html.Div([
            
            # Only chart and summary cards - filter panel and chart icons moved to static modal layout
            dcc.Graph(
                id='cost-chart',
                figure=fig,
                config={
                    'displayModeBar': False,
                    'modeBarButtonsToRemove': ['select2d', 'lasso2d'],
                    'displaylogo': False,
                    'toImageButtonOptions': {
                        'format': 'png',
                        'filename': f'{cost_data["account"]}_cost_breakdown',
                        'height': 500,
                        'width': 900,
                        'scale': 2
                    }
                },
                style={'height': '520px', 'width': '100%'}
            )
        ])
        
    def render_cost_module(self, accounts_data, current_index, auto_refresh_enabled, n_intervals, selected_account, triggered_id, time_period='6month', chart_type='bar', custom_start_date=None, custom_end_date=None, granularity='MONTHLY'):
        """Render Cost Monitor with account-only dropdown (no regions)"""
        
        
        # ✅ Get unique account names for dropdown
        unique_account_names = self.get_unique_account_names(accounts_data)
        all_account_keys = list(accounts_data.keys())  # Keep original for cycling
        
        # Update cost monitor accounts
        self.accounts = accounts_data
        
       
        # Manual mode: handle base account name selection
        if selected_account and selected_account in unique_account_names:
            # Convert base account name to full account-region key
            current_account = self.find_account_with_region(accounts_data, selected_account)
        else:
            # Default to first account
            current_account = all_account_keys[0]
        return_index = current_index
        
        try:
            # Get cost data
            cost_data = self.get_cost_data(current_account, time_period, custom_start_date, custom_end_date, granularity)
            
            # ✅ Header shows base account name for cleaner display
            base_account_display = current_account.split(' (')[0] if ' (' in current_account else current_account
            
            # Header section with cleaner account display
            header_section = html.Div([
                html.H1("Cost Monitor", style={
                    'fontSize': '24px',
                    'fontWeight': '700',
                    'color': TEXT_SECONDARY,
                    'margin': '0 0 7px 0'
                }),
                html.Div([
                    html.Span("Current: ", style={'fontSize': '14px', 'color': TEXT_SUBTLE, 'marginRight': '4px'}),
                    html.Span(base_account_display, style={'fontSize': '14px', 'fontWeight': '600', 'color': PRIMARY}),
                    html.Span(" (Manual Mode)", 
                            style={'fontSize': '12px', 'color': TEXT_MUTED, 'marginLeft': '6px'})
                ])
            ], style={'marginBottom': '24px'})
            
            if cost_data['status'] == 'success':
                if cost_data.get('period_type') == 'custom':
                   
                    granularity = cost_data.get('granularity', 'MONTHLY')
                    date_span = cost_data.get('date_span_days', 0)
                    
                    total_label = f"Custom Range ({date_span} days)"
                    total_value = cost_data.get('total_cost', 0)
                    
                    if granularity == 'DAILY':
                        avg_label = "Daily Average"
                    else:
                        avg_label = "Period Average"
                    
                    avg_value = cost_data.get('average_cost', 0)
                    total_color = SUCCESS  
                    avg_color = INFO

                elif cost_data.get('period_type') == '1month':
                    total_label = "Last 30 Days"
                    total_value = cost_data.get('total_cost', 0)
                    avg_label = "Daily Average"
                    avg_value = cost_data.get('average_cost', 0)
                    total_color = SUCCESS  
                    avg_color = INFO

                elif cost_data.get('period_type') == 'yeartodate':
                    total_label = "Year to Date"
                    total_value = cost_data.get('total_cost', 0)
                    avg_label = "Monthly Average"
                    avg_value = cost_data.get('average_cost', 0)
                    total_color = SUCCESS  
                    avg_color = INFO

                else:
                    total_label = "6-Month Total" 
                    total_value = cost_data.get('total_cost', 0)
                    avg_label = "Monthly Average"
                    avg_value = cost_data.get('average_cost', 0)
                    total_color = SUCCESS  
                    avg_color = INFO
                    
                # Cost cards section
                cost_cards = html.Div([
                    html.Div([
                        html.Div([
                            html.Div(total_label.upper(), style={
                                'fontSize': '11px',
                                'fontWeight': '600',
                                'color': TEXT_SUBTLE,
                                'textTransform': 'uppercase',
                                'letterSpacing': '0.05em',
                                'marginBottom': '12px'
                            }),
                            html.Div(f"${total_value:.2f}", style={
                                'fontSize': '28px',
                                'fontWeight': '700',
                                'color': total_color,
                                'lineHeight': '1'
                            })
                        ])
                    ], style={
                        'backgroundColor': BG_CARD,
                        'border': f'1px solid {SURFACE_BORDER}',
                        'borderRadius': '8px',
                        'padding': '20px',
                        'minWidth': '140px'
                    }),
                    
                    html.Div([
                        html.Div([
                            html.Div(avg_label.upper(), style={
                                'fontSize': '11px',
                                'fontWeight': '600',
                                'color': TEXT_SUBTLE,
                                'textTransform': 'uppercase',
                                'letterSpacing': '0.05em',
                                'marginBottom': '8px'
                            }),
                            html.Div(f"${avg_value:.2f}", style={
                                'fontSize': '28px',
                                'fontWeight': '700',
                                'color': avg_color,
                                'lineHeight': '1'
                            })
                        ])
                    ], style={
                        'backgroundColor': BG_CARD,
                        'border': f'1px solid {SURFACE_BORDER}',
                        'borderRadius': '8px',
                        'padding': '20px',
                        'minWidth': '140px'
                    })
                    
                ], style={'display': 'flex', 'gap': '12px', 'marginBottom': '24px'})
                
                # Chart section
                chart_section = html.Div([
                    self.create_cost_visualisation(cost_data, chart_type)
                ])
                
                main_content = html.Div([cost_cards, chart_section], 
                                        style={'display': 'flex', 'flexDirection': 'column', 'gap': '8px'})
            else:
                # Error handling
                main_content = html.Div([
                    html.Div([
                        html.Div("❌ Error Loading Cost Data", style={'fontSize': '18px', 'fontWeight': '600', 'color': ERROR, 'marginBottom': '16px'}),
                        html.Div(cost_data.get('message', 'Unknown error'), style={'fontSize': '14px', 'color': TEXT_MUTED})
                    ], style={'backgroundColor': BG_CARD, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '8px', 'padding': '20px'})
                ])
            
            return [header_section, main_content], return_index
                
        except Exception as e:
            print(f"❌ Error in render_cost_module: {str(e)}")
            error_content = html.Div([
                html.Div([
                    html.Div("❌ Rendering Error", style={'fontSize': '18px', 'fontWeight': '600', 'color': ERROR, 'marginBottom': '16px'}),
                    html.Div(str(e), style={'fontSize': '14px', 'color': TEXT_MUTED})
                ], style={'backgroundColor': BG_CARD, 'border': f'1px solid {SURFACE_BORDER}', 'borderRadius': '8px', 'padding': '20px'})
            ])
            return [error_content], return_index
