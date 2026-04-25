import boto3
import pandas as pd
from datetime import datetime
import json
import os
from typing import Dict, List, Optional
from dash import html
from colors import *
from portfolio_demo import PORTFOLIO_OFFLINE_MODE, get_demo_ec2_accounts, get_demo_ec2_instances

class EC2Dashboard:
    def __init__(self):
        self.accounts = {}  # Will store account-region combinations
        self.session_cache = {}
        self.current_account_index = 0
        self.load_accounts_from_config()
        
    def load_accounts_from_config(self):
        """Load AWS accounts from config file"""
        if PORTFOLIO_OFFLINE_MODE:
            self.accounts = get_demo_ec2_accounts()
            print(f"[Portfolio Mode] Loaded {len(self.accounts)} demo account-region combinations")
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
                            account_region_key = f"{account['name']} ({region})"
                            self.add_account(
                                account_region_key,
                                account['access_key'],
                                account['secret_key'],
                                region
                            )
                print(f"✅ Loaded {len(self.accounts)} account-region combinations from {config_file}")
            else:
                print(f"⚠️ Config file {config_file} not found. Please create it with your AWS accounts.")
        except Exception as e:
            print(f"❌ Error loading config file: {str(e)}")
        
    def add_account(self, account_name: str, access_key: str, secret_key: str, region: str = 'us-east-1'):
        """Add AWS account credentials"""
        self.accounts[account_name] = {
            'access_key': access_key,
            'secret_key': secret_key,
            'region': region
        }
        
    def get_ec2_client(self, account_name: str):
        """Get EC2 client for specific account"""
        if account_name not in self.accounts:
            raise ValueError(f"Account {account_name} not found")
            
        if account_name not in self.session_cache:
            account = self.accounts[account_name]
            session = boto3.Session(
                aws_access_key_id=account['access_key'],
                aws_secret_access_key=account['secret_key'],
                region_name=account['region']
            )
            self.session_cache[account_name] = session
            
        return self.session_cache[account_name].client('ec2')
    
    def get_instances(self, account_name: str) -> List[Dict]:
        """Get all EC2 instances for an account"""
        if PORTFOLIO_OFFLINE_MODE:
            return get_demo_ec2_instances(account_name)

        try:
            ec2_client = self.get_ec2_client(account_name)
            response = ec2_client.describe_instances()
            
            instances = []
            for reservation in response['Reservations']:
                for instance in reservation['Instances']:
                    instance_data = {
                        'InstanceId': instance['InstanceId'],
                        'InstanceType': instance['InstanceType'],
                        'State': instance['State']['Name'],
                        'LaunchTime': instance['LaunchTime'],
                        'Platform': instance.get('Platform', 'linux'),
                        'PublicIpAddress': instance.get('PublicIpAddress', 'N/A'),
                        'PrivateIpAddress': instance.get('PrivateIpAddress', 'N/A'),
                        'VpcId': instance.get('VpcId', 'N/A'),
                        'SubnetId': instance.get('SubnetId', 'N/A'),
                        'Account': account_name,
                        'Region': self.accounts[account_name]['region']
                    }
                    
                    # Add tags
                    tags = {}
                    if 'Tags' in instance:
                        for tag in instance['Tags']:
                            tags[tag['Key']] = tag['Value']
                    
                    instance_data['Name'] = tags.get('Name', 'Unnamed')
                    instance_data['Environment'] = tags.get('Environment', 'Unknown')
                    instance_data['Project'] = tags.get('Project', 'Unknown')
                    instance_data['Schedule'] = tags.get('Schedule', None)
                    
                    instances.append(instance_data)
                    
            return instances
        except Exception as e:
            print(f"Error fetching instances for {account_name}: {str(e)}")
            return []

# Define dark professional state styling
STATE_INFO = {
    'running': {'color': '#22c55e', 'bg': 'rgba(34, 197, 94, 0.1)', 'border': '#22c55e'},
    'stopped': {'color': '#ef4444', 'bg': 'rgba(239, 68, 68, 0.1)', 'border': '#ef4444'},
    'pending': {'color': '#f59e0b', 'bg': 'rgba(245, 158, 11, 0.1)', 'border': '#f59e0b'},
    'terminated': {'color': '#6b7280', 'bg': 'rgba(107, 114, 128, 0.1)', 'border': '#6b7280'},
    'shutting-down': {'color': '#f97316', 'bg': 'rgba(249, 115, 22, 0.1)', 'border': '#f97316'},
    'stopping': {'color': '#f97316', 'bg': 'rgba(249, 115, 22, 0.1)', 'border': '#f97316'}
}

def create_instance_card(instance):
    """Create instance card with dark theme styling"""
    state = instance['State']
    state_info = STATE_INFO.get(state, STATE_INFO['terminated'])
    
   
    
    return html.Div([
        # Card header with state indicator
        html.Div([
            html.Div([
                html.Span('●', style={
                    'color': state_info['color'],
                    'fontSize': '14px',
                    'marginRight': '8px'
                }),
                html.Span(state.upper(), style={
                    'fontSize': '11px',
                    'fontWeight': '600',
                    'padding': '4px 8px',
                    'borderRadius': '12px',
                    'backgroundColor': state_info['bg'],
                    'color': state_info['color'],
                    'border': f"1px solid {state_info['border']}40"
                })
            ], style={'display': 'flex', 'alignItems': 'center'}),
            
            html.Div(instance['InstanceType'], style={
                'fontSize': '11px',
                'backgroundColor': SURFACE_INTERACTIVE,
                'color': TEXT_MUTED,
                'padding': '4px 8px',
                'borderRadius': '6px',
                'fontWeight': '500'
            })
        ], style={
            'display': 'flex',
            'justifyContent': 'space-between',
            'alignItems': 'center',
            'marginBottom': '16px'
        }),
        
        # Instance details
        html.Div([
            html.H3(instance['Name'], style={
                'fontSize': '16px',
                'fontWeight': '600',
                'color': TEXT_PRIMARY,
                'marginBottom': '4px',
                'margin': '0'
            }),
            html.P(instance['InstanceId'], style={
                'fontSize': '12px',
                'fontFamily': 'Monaco, Consolas, monospace',
                'color': TEXT_MUTED,
                'marginBottom': '12px',
                'margin': '0'
            }),
        ]),
        
        # Additional info
        html.Div([
            html.Div([
                html.Span('🌐 ', style={'marginRight': '4px'}),
                html.Span(instance['PublicIpAddress'], style={
                    'fontSize': '12px',
                    'color': TEXT_MUTED
                })
            ], style={'marginBottom': '4px'}),
            
            # Schedule if exists
            html.Div([
                html.Span('⏰ ', style={'marginRight': '4px'}),
                html.Span(instance.get('Schedule', 'No schedule'), style={
                    'fontSize': '11px',
                    'color': TEXT_MUTED
                })
            ] if instance.get('Schedule') else [])
        ])
        
    ], style={
        'backgroundColor': BG_CARD,
        'borderRadius': '8px',
        'border': f'1px solid {SURFACE_BORDER}',
        'padding': '16px',
        'transition': 'all 0.2s ease',
        'cursor': 'default',
        'height': '160px',
        'display': 'flex',
        'flexDirection': 'column'
    })

def render_ec2_module(accounts_data, current_index, auto_refresh_enabled, n_intervals, selected_account, triggered_id, dashboard_instance):
    """Render the EC2 State module with dark theme styling"""
    account_names = list(accounts_data.keys())
    
    
    # Update dashboard accounts
    dashboard_instance.accounts = accounts_data
    
    # Determine current account based on mode
    if auto_refresh_enabled:
        if n_intervals > 0 and triggered_id == 'interval-component':
            current_index = (current_index + 1) % len(account_names)
        current_account = account_names[current_index]
        return_index = current_index
    else:
        if selected_account and selected_account in account_names:
            current_account = selected_account
        else:
            current_account = account_names[0]
        return_index = current_index
    
    # Get instances for current account
    try:
        instances = dashboard_instance.get_instances(current_account)
        
        # Sort by launch time (most recent first) if instances exist
        if instances:
            df = pd.DataFrame(instances)
            df['LaunchTime'] = pd.to_datetime(df['LaunchTime'])
            df = df.sort_values('LaunchTime', ascending=False)
            total_instances = len(df)
            running_count = len([i for i in instances if i['State'] == 'running'])
            stopped_count = len([i for i in instances if i['State'] == 'stopped'])
            pending_count = len([i for i in instances if i['State'] == 'pending'])
        else:
            df = pd.DataFrame()
            total_instances = running_count = stopped_count = pending_count = 0
        
        # Header with stats cards
        header_section = html.Div([
            # Title section with current account display
            html.Div([
                html.Div([
                    html.H1("EC2 Instances", style={
                        'fontSize': '24px',
                        'fontWeight': '700',
                        'color': TEXT_PRIMARY,
                        'margin': '0'
                    }),
                    # Show current account when auto-refresh is enabled
                    html.Div([
                        html.Span("Current: ", style={
                            'fontSize': '14px',
                            'color': TEXT_MUTED,
                            'marginRight': '4px'
                        }),
                        html.Span(current_account, style={
                            'fontSize': '14px',
                            'fontWeight': '600',
                            'color': PRIMARY
                        }),
                        html.Span(" (Auto-cycling)" if auto_refresh_enabled else " (Manual)", style={
                            'fontSize': '12px',
                            'color': TEXT_MUTED,
                            'marginLeft': '6px'
                        })
                    ], style={
                        'display': 'flex',
                        'alignItems': 'center',
                        'marginTop': '4px'
                    })
                ], style={'flex': '1'})
            ], style={
                'display': 'flex',
                'alignItems': 'flex-start',
                'marginBottom': '24px'
            }),
            
            # Stats cards row
            html.Div([
                # Total instances card
                html.Div([
                    html.Div([
                        html.Div("TOTAL INSTANCES", style={
                            'fontSize': '11px',
                            'fontWeight': '600',
                            'color': TEXT_SUBTLE,
                            'textTransform': 'uppercase',
                            'letterSpacing': '0.05em',
                            'marginBottom': '8px'
                        }),
                        html.Div(str(total_instances), style={
                            'fontSize': '28px',
                            'fontWeight': '700',
                            'color': TEXT_PRIMARY,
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
                
                # Running instances card
                html.Div([
                    html.Div([
                        html.Div("RUNNING", style={
                            'fontSize': '11px',
                            'fontWeight': '600',
                            'color': TEXT_SUBTLE,
                            'textTransform': 'uppercase',
                            'letterSpacing': '0.05em',
                            'marginBottom': '8px'
                        }),
                        html.Div([
                            html.Span(str(running_count), style={
                                'fontSize': '28px',
                                'fontWeight': '700',
                                'color': SUCCESS,
                                'lineHeight': '1'
                            })
                        ])
                    ])
                ], style={
                    'backgroundColor': BG_CARD,
                    'border': f'1px solid {SURFACE_BORDER}',
                    'borderRadius': '8px',
                    'padding': '20px',
                    'minWidth': '140px'
                }),
                
                # Stopped instances card
                html.Div([
                    html.Div([
                        html.Div("STOPPED", style={
                            'fontSize': '11px',
                            'fontWeight': '600',
                            'color': TEXT_SUBTLE,
                            'textTransform': 'uppercase',
                            'letterSpacing': '0.05em',
                            'marginBottom': '8px'
                        }),
                        html.Div([
                            html.Span(str(stopped_count), style={
                                'fontSize': '28px',
                                'fontWeight': '700',
                                'color': ERROR,
                                'lineHeight': '1'
                            })
                        ])
                    ])
                ], style={
                    'backgroundColor': BG_CARD,
                    'border': f'1px solid {SURFACE_BORDER}',
                    'borderRadius': '8px',
                    'padding': '20px',
                    'minWidth': '140px'
                }),
                
                # Pending instances card
                html.Div([
                    html.Div([
                        html.Div("PENDING", style={
                            'fontSize': '11px',
                            'fontWeight': '600',
                            'color': TEXT_SUBTLE,
                            'textTransform': 'uppercase',
                            'letterSpacing': '0.05em',
                            'marginBottom': '8px'
                        }),
                        html.Div([
                            html.Span(str(pending_count), style={
                                'fontSize': '28px',
                                'fontWeight': '700',
                                'color': WARNING,
                                'lineHeight': '1'
                            })
                        ])
                    ])
                ], style={
                    'backgroundColor': BG_CARD,
                    'border': f'1px solid {SURFACE_BORDER}',
                    'borderRadius': '8px',
                    'padding': '20px',
                    'minWidth': '140px'
                })
                
            ], style={
                'display': 'flex',
                'gap': '16px',
                'marginBottom': '24px'
            })
            
        ])
        
        # Instance grid
        if total_instances > 0:
            cards = []
            for _, instance in df.iterrows():
                card = create_instance_card(instance.to_dict())
                cards.append(card)
            
            # Force horizontal layout using flexbox for better control
            cards_grid = html.Div(cards, style={
                'display': 'grid',
                'gridTemplateColumns': 'repeat(5, 1fr)',  # Fixed 5 cards per row
                'gap': '16px',
                'width': '100%'
            })
            
            content = [header_section, cards_grid]
        else:
            # Empty state
            empty_state = html.Div([
                html.Div([
                    html.Div("🖥️", style={
                        'fontSize': '48px',
                        'marginBottom': '16px',
                        'opacity': '0.3'
                    }),
                    html.H3("No EC2 Instances", style={
                        'fontSize': '18px',
                        'fontWeight': '600',
                        'color': TEXT_PRIMARY,
                        'marginBottom': '8px',
                        'margin': '0 0 8px 0'
                    }),
                    html.P("No instances found in the selected account.", style={
                        'color': TEXT_MUTED,
                        'fontSize': '14px',
                        'margin': '0'
                    })
                ], style={
                    'textAlign': 'center',
                    'padding': '48px 24px'
                })
            ], style={
                'backgroundColor': BG_CARD,
                'border': f'1px solid {SURFACE_BORDER}',
                'borderRadius': '8px'
            })
            
            content = [header_section, empty_state]
        
        return content, return_index
        
    except Exception as e:
        error_content = html.Div([
            html.Div([
                html.Div("⚠️", style={
                    'fontSize': '32px',
                    'marginBottom': '16px',
                    'color': ERROR
                }),
                html.H3("Connection Error", style={
                    'fontSize': '18px',
                    'fontWeight': '600',
                    'color': TEXT_PRIMARY,
                    'marginBottom': '8px',
                    'margin': '0 0 8px 0'
                }),
                html.P(f"Failed to fetch data from {current_account}: {str(e)}", style={
                    'color': ERROR,
                    'fontSize': '12px',
                    'margin': '0'
                })
            ], style={
                'textAlign': 'center',
                'padding': '48px 24px'
            })
        ], style={
            'backgroundColor': BG_CARD,
            'border': f'1px solid {SURFACE_BORDER}',
            'borderLeft': f'4px solid {ERROR}',
            'borderRadius': '8px'
        })
        return [error_content], return_index
