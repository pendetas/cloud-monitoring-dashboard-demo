"""
JIRA Business Layer - Calculations & Aggregations
===================================================
Purpose: Read from S3 Parquet files, perform calculations, return structured data
Architecture: Business Layer (between Collection and Visualization)
Input: S3 Parquet files (sprint_events.parquet, sprints.parquet)
Output: Structured data (dicts, DataFrames) ready for visualization
"""
import pandas as pd
import os
import warnings
from datetime import datetime, timezone, timedelta
import boto3
import json
import io
from portfolio_demo import PORTFOLIO_OFFLINE_MODE, get_demo_active_sprints, get_demo_sprint_burndown


#suppress future warning
warnings.filterwarnings('ignore', category=FutureWarning, message='.*DataFrame concatenation.*')

def read_file_s3(file_key):
    """
    Read Parquet file from S3 using direct boto3 (Dashboard read-only)
    
    Args:
        file_key: S3 object key (e.g., 'sprint_events.parquet')
        
    Returns:
        pandas DataFrame or None if file doesn't exist
    """
    # Load S3 config from src/ folder
    config_path = os.path.join(os.path.dirname(__file__), 's3_config.json')
    
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        print(f"[ERROR] S3 config not found: {config_path}")
        return None
    
    # Create S3 client with credentials
    s3_client = boto3.client(
        's3',
        region_name=config['region'],
        aws_access_key_id=config['aws_access_key_id'],
        aws_secret_access_key=config['aws_secret_access_key']
    )
    
    bucket = config['bucket']
    
    # Download and read Parquet file
    try:
        response = s3_client.get_object(Bucket=bucket, Key=file_key)
        file_bytes = response['Body'].read()
        df = pd.read_parquet(io.BytesIO(file_bytes))
        return df
    except s3_client.exceptions.NoSuchKey:
        print(f"[ERROR] File not found in S3: s3://{bucket}/{file_key}")
        return None
    except Exception as e:
        print(f"[ERROR] Failed to read from S3: {e}")
        return None

def get_sprint_events(sprint_id):
    """
    Read events for a specific sprint from S3 sprint_events.parquet
    
    Args:
        sprint_id: Sprint ID to filter for
        
    Returns:
        DataFrame of events for this sprint, sorted by event_datetime
        Returns empty DataFrame if sprint not found or file missing
    """
    # Load config to get file key
    config_path = os.path.join(os.path.dirname(__file__), 's3_config.json')
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    file_key = config['keys']['sprint_events']
    
    # Download Parquet file from S3
    df = read_file_s3(file_key)
    
    if df is None:
        print(f"[ERROR] Events file not found in S3: {file_key}")
        return pd.DataFrame()
    
    # Filter for this sprint only
    sprint_events = df[df['sprint_id'] == sprint_id].copy()
    
    # Sort chronologically
    sprint_events = sprint_events.sort_values('event_datetime')
    
    return sprint_events


def get_all_active_sprints():
    """
    Read active sprints from S3 sprints.parquet tracking file
    
    Returns:
        List of active sprint dicts with metadata
        Returns empty list if no active sprints or file missing
    """
    if PORTFOLIO_OFFLINE_MODE:
        sprints_list = get_demo_active_sprints()
        print(f"[Portfolio Mode] Found {len(sprints_list)} demo active sprints")
        return sprints_list

    # Load config to get file key
    config_path = os.path.join(os.path.dirname(__file__), 's3_config.json')
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    file_key = config['keys']['sprints']
    
    # Download tracking file from S3
    df = read_file_s3(file_key)
    
    if df is None:
        print(f"[ERROR] Tracking file not found in S3: {file_key}")
        return []
    
    # Filter for active sprints only
    active_sprints = df[df['status'] == 'active']
    
    # Convert to list of dicts for easy consumption
    sprints_list = []
    for idx, row in active_sprints.iterrows():
        sprint = {
            'sprint_id': int(row['sprint_id']),
            'sprint_name': row['sprint_name'],
            'status': row['status'],
            'last_updated_at': row['last_updated_at']
        }
        sprints_list.append(sprint)
    
    print(f"[Business] Found {len(sprints_list)} active sprints from S3")
    return sprints_list


def calculate_initial_scope(events_df, sprint_start_date):
    """
    Calculate how many issues were in sprint at start time
    Args:
        events_df: DataFrame of events for this sprint (from get_sprint_events)
        sprint_start_date: Sprint start datetime (timezone-aware)
        
    Returns:
        Integer count of initial scope
    """
    if events_df.empty:
        return 0
    
    # Convert to datetime for comparison (avoid timezone issues)
    if sprint_start_date is not None:
        sprint_start_dt = pd.to_datetime(sprint_start_date)
        # Filter events that happened BEFORE sprint start
        before_start = events_df[events_df['event_datetime'] < sprint_start_dt]
    else:
        before_start = events_df.iloc[0:0]  # Empty dataframe
    
    # Sum up all change_delta values (can be +1 or -1)
    initial_scope = before_start['change_delta'].sum()
    
    # Ensure non-negative
    initial_scope = max(0, int(initial_scope))
    
    
    return initial_scope


def calculate_running_count(events_df, sprint_start_date, initial_scope):
    """
    Calculate running issue count throughout sprint duration
    
    This creates the actual burndown line by tracking scope changes over time.
    Based on logic from jira_module.py match_remaining_count()
    
    Args:
        events_df: DataFrame of events for this sprint
        sprint_start_date: Sprint start datetime (for filtering)
        initial_scope: Starting issue count
        
    Returns:
        List of tuples: [(event_datetime, running_count), ...]
        Sorted chronologically
    """
    if events_df.empty:
        return []
    
    # Convert to datetime for comparison (avoid timezone issues)
    if sprint_start_date is not None:
        sprint_start_dt = pd.to_datetime(sprint_start_date)
        # Filter events DURING sprint (after start)
        during_sprint = events_df[events_df['event_datetime'] >= sprint_start_dt].copy()
    else:
        during_sprint = events_df.iloc[0:0]  # Empty dataframe
    
    # Sort chronologically
    during_sprint = during_sprint.sort_values('event_datetime')
    
    # Calculate running count
    running_count = initial_scope
    burndown_points = []
    
    for idx, event in during_sprint.iterrows():
        # Apply change
        running_count += event['change_delta']
        
        # Prevent negative counts
        running_count = max(0, running_count)
        
        # Store point
        burndown_points.append({
            'event_datetime': event['event_datetime'],
            'issue_key': event['issue_key'],
            'event_type': event['event_type'],
            'issue_action': event['issue_action'],
            'change_delta': event['change_delta'],
            'running_count': running_count
        })
    
    
    return burndown_points


def build_chart_data(burndown_points, sprint_start_date, sprint_end_date, initial_scope, sprint_complete_date=None):
    """
    Generate chart data structures for visualization
    
    Based on logic from jira_module.py build_chart() (lines 450-511)
    Converts burndown points into chart-ready arrays
    
    Args:
        burndown_points: List of dicts from calculate_running_count()
        sprint_start_date: Sprint start datetime
        sprint_end_date: Sprint end datetime (or current date if ongoing)
        initial_scope: Starting issue count
        sprint_complete_date: Sprint completion datetime (optional)
        
    Returns:
        Dict with chart data:
        {
            'x_axis': ['Oct 15', 'Oct 16', ...],
            'x_positions': [0.0, 0.5, 1.2, ...],
            'actual_line': [15, 14, 12, ...],
            'ideal_line': [15, 13, 11, ...],
            'is_overdue': True/False
        }
    """
    if not sprint_end_date:
        sprint_end_date = datetime.now(timezone.utc)
    
   
    
    current_date = datetime.now(timezone.utc)
    is_overdue = False
    
    # Convert to string comparison to avoid timezone issues
    if sprint_end_date is not None:
        # Convert to ISO format string for comparison
        sprint_end_str = pd.to_datetime(sprint_end_date).strftime('%Y-%m-%d')
        current_str = current_date.strftime('%Y-%m-%d')
        is_overdue = not sprint_complete_date and sprint_end_str < current_str
    else:
        is_overdue = False
    
    if is_overdue:
        # STATE 1: Overdue sprint - extend timeline to show current progress
        actual_end_date = current_date
        is_overdue = True
    else:
        # STATE 2 & 3: Normal sprint or completed sprint - use planned timeline
        
        actual_end_date = sprint_end_date
    
    # Convert to datetime objects for date operations
    if sprint_start_date is not None:
        sprint_start_dt = pd.to_datetime(sprint_start_date)
        start_date = sprint_start_dt.date()
    else:
        start_date = datetime.now().date()
    
    if actual_end_date is not None:
        end_date = pd.to_datetime(actual_end_date).date()
    else:
        end_date = datetime.now().date()
    
    # Build X-axis: Date labels for full sprint timeline
    x_axis_dates = []
    current_date_iter = start_date
    
    while current_date_iter <= end_date:
        x_axis_dates.append(current_date_iter.strftime('%b %d'))
        current_date_iter += timedelta(days=1)
    
    # Build actual line: Position each change by timestamp
    x_positions = []
    actual_line = []
    
    # Start point at beginning
    x_positions.append(0.0)
    actual_line.append(initial_scope)
    
    # Add each burndown point with fractional position
    for point in burndown_points:
        event_datetime = point['event_datetime']
        running_count = point['running_count']
        
        # Calculate fractional position
        change_date = event_datetime.date()
        change_time = event_datetime.time()
        
        # Days since sprint start (use start_date from above)
        days_elapsed = (change_date - start_date).days
        
        # Add fractional part (time of day as 0.0 to 0.99)
        hours_fraction = (change_time.hour + change_time.minute / 60.0) / 24.0
        exact_position = days_elapsed + hours_fraction
        
        x_positions.append(exact_position)
        actual_line.append(running_count)
    
    # Build ideal line: Linear decline from initial_scope to 0
    ideal_line = []
    for i in range(len(x_axis_dates)):
        if len(x_axis_dates) > 1:
            progress = i / (len(x_axis_dates) - 1)
            ideal_value = initial_scope * (1 - progress)
        else:
            ideal_value = initial_scope
        ideal_line.append(max(0, round(ideal_value, 1)))
    
    
    
    return {
        'x_axis': x_axis_dates,
        'x_positions': x_positions,
        'actual_line': actual_line,
        'ideal_line': ideal_line,
        'is_overdue': is_overdue
    }


def get_sprint_burndown(sprint_id):
    """
    Main business layer function - Get complete burndown data for a sprint
    
    This is the PRIMARY ENTRY POINT called by Visualization Layer.
    Orchestrates all calculations and returns data ready for chart rendering.
    
    Args:
        sprint_id: Sprint ID to get burndown for
        
    Returns:
        Dict with complete sprint burndown data:
        {
            'status': 'success',
            'sprint_id': 123,
            'sprint_name': 'FIN Sprint 45',
            'project_name': 'Finance',
            'board_name': 'Finance Board',
            'sprint_start_date': datetime(...),
            'sprint_end_date': datetime(...),
            'sprint_complete_date': datetime(...) or None,
            'initial_scope': 15,
            'final_scope': 3,
            'chart_data': {
                'x_axis': [...],
                'x_positions': [...],
                'actual_line': [...],
                'ideal_line': [...]
            }
        }
    """
    
    if PORTFOLIO_OFFLINE_MODE:
        print(f"[Portfolio Mode] Processing demo sprint {sprint_id}...")
        return get_demo_sprint_burndown(sprint_id)

    print(f"[Business] Processing sprint {sprint_id} from S3...")
    
    # Step 1: Read events for this sprint from S3
    events_df = get_sprint_events(sprint_id)
    
    if events_df.empty:
        return {
            'status': 'error',
            'message': f'No events found for sprint {sprint_id}',
            'sprint_id': sprint_id,
            'chart_data': {},
            'initial_scope': 0,
            'final_scope': 0
        }
    
    # Step 2: Extract sprint metadata from events
    first_event = events_df.iloc[0]
    sprint_name = first_event['sprint_name']
    project_name = first_event['project_name']
    board_name = first_event['board_name']
    
    # Convert pandas timestamps (handle NaT)
    sprint_start_date = first_event['sprint_start_date']
    sprint_end_date = first_event['sprint_end_date']
    sprint_complete_date = first_event['sprint_complete_date']
    
    if pd.isna(sprint_start_date):
        sprint_start_date = None
    if pd.isna(sprint_end_date):
        sprint_end_date = None
    if pd.isna(sprint_complete_date):
        sprint_complete_date = None
    
    # Step 3: Calculate initial scope
    if sprint_start_date is None:
        print("[Business] Warning: No sprint start date, cannot calculate initial scope")
        initial_scope = 0
    else:
        initial_scope = calculate_initial_scope(events_df, sprint_start_date)
    
    # Step 4: Calculate running count
    if sprint_start_date is None:
        burndown_points = []
    else:
        burndown_points = calculate_running_count(events_df, sprint_start_date, initial_scope)
    
    # Step 5: Get final scope
    if burndown_points:
        final_scope = burndown_points[-1]['running_count']
    else:
        final_scope = initial_scope
    
    # Step 6: Build chart data
    if sprint_start_date is None or sprint_end_date is None:
        
        sprint_start_date = sprint_start_date or datetime.now(timezone.utc)
        sprint_end_date = sprint_end_date or datetime.now(timezone.utc)
    
    chart_data = build_chart_data(burndown_points, sprint_start_date, sprint_end_date, initial_scope, sprint_complete_date)
    
    print(f"[Business] Sprint {sprint_id} complete: initial={initial_scope}, final={final_scope}")
    
    return {
        'status': 'success',
        'sprint_id': sprint_id,
        'sprint_name': sprint_name,
        'project_name': project_name,
        'board_name': board_name,
        'sprint_start_date': sprint_start_date,
        'sprint_end_date': sprint_end_date,
        'sprint_complete_date': sprint_complete_date,
        'initial_scope': initial_scope,
        'final_scope': final_scope,
        'chart_data': chart_data
    }
