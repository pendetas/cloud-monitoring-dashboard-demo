"""
JIRA Data Collection Lambda - Event-Based Parquet Export
=========================================================
Purpose: Extract raw sprint events and save to Parquet for historical analysis
Output: S3 sprint_events.parquet (append-only)
"""
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import json
import os
import io
import boto3
from datetime import datetime, timezone
import requests
import base64
import warnings

# Suppress FutureWarning for DataFrame concatenation
warnings.filterwarnings('ignore', category=FutureWarning, message='.*DataFrame concatenation.*')

# ============================================================================
# S3 Configuration for Lambda 
# ============================================================================
S3_BUCKET = os.environ.get('S3_BUCKET', 'portfolio-monitoring-demo-data')
S3_KEY_EVENTS = os.environ.get('S3_KEY_EVENTS', 'sprint_events.parquet')
S3_KEY_SPRINTS = os.environ.get('S3_KEY_SPRINTS', 'sprints.parquet')
s3_client = boto3.client('s3')


# ============================================================================
# S3 Helper Functions for Lambda
# ============================================================================
def read_parquet_from_s3(file_key):
    """
    Read Parquet file from S3 (Lambda version - IAM role auth)
    
    Args:
        file_key: S3 object key
        
    Returns:
        pandas DataFrame or None if file doesn't exist
    """
    try:
        response = s3_client.get_object(Bucket=S3_BUCKET, Key=file_key)
        file_bytes = response['Body'].read()
        df = pd.read_parquet(io.BytesIO(file_bytes))
        return df
    except s3_client.exceptions.NoSuchKey:
        return None
    except Exception as e:
        print(f"[ERROR] Failed to read from S3: {e}")
        return None


def write_parquet_to_s3(df, file_key, schema=None):
    """
    Write Parquet file to S3 (Lambda version - IAM role auth)
    
    Args:
        df: pandas DataFrame to upload
        file_key: S3 object key
        schema: PyArrow schema (optional, for type enforcement)
    """
    try:
        buffer = io.BytesIO()
        
        if schema:
            table = pa.Table.from_pandas(df, schema=schema)
            pq.write_table(table, buffer, compression='snappy')
        else:
            df.to_parquet(buffer, index=False, compression='snappy')
        
        buffer.seek(0)
        parquet_bytes = buffer.getvalue()
        
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=file_key,
            Body=parquet_bytes
        )
        
        print(f"[S3] Uploaded {len(df)} rows to s3://{S3_BUCKET}/{file_key}")
    
    except Exception as e:
        raise Exception(f"[S3] Failed to upload {file_key}: {e}")


# ============================================================================
# JIRA API Client
# ============================================================================

class JiraAPIClient:
    """JIRA API client for Collection Layer """
    
    def __init__(self):
        self.jira_config = {}
        self.session_cache = {}
        self.load_jira_config()
    
    def load_jira_config(self):
        """Load JIRA configuration from config file"""
        config_file = 'jira_config.json'
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_paths = [
            config_file,
            os.path.join(script_dir, config_file),
        ]
        
        for config_path in config_paths:
            try:
                if os.path.exists(config_path):
                    with open(config_path, 'r') as f:
                        self.jira_config = json.load(f)
                        return
            except Exception as e:
                print(f"Error reading config from {config_path}: {str(e)}")
                continue
        
        print("JIRA config file not found")
    
    def get_jira_session(self, user_name: str = None):
        """Get JIRA session with authentication"""
        if not self.jira_config:
            raise ValueError("JIRA configuration not loaded")
        
        users = self.jira_config.get('users', [])
        enabled_users = [u for u in users if u.get('enabled', False)]
        
        if not enabled_users:
            raise ValueError("No enabled JIRA users found in configuration")
        
        if user_name:
            user_config = next((u for u in enabled_users if u['name'] == user_name), None)
            if not user_config:
                raise ValueError(f"User {user_name} not found or not enabled")
        else:
            user_config = enabled_users[0]
        
        user_key = user_config['name']
        
        if user_key not in self.session_cache:
            session = requests.Session()
            
            email = user_config['email']
            api_token = user_config['api_token']
            auth_string = f"{email}:{api_token}"
            encoded_auth = base64.b64encode(auth_string.encode()).decode()
            
            session.headers.update({
                'Authorization': f'Basic {encoded_auth}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            })
            
            self.session_cache[user_key] = {
                'session': session,
                'base_url': self.jira_config['jira_base_url'],
                'user': user_config['name']
            }
        
        return self.session_cache[user_key]
    
    def _get_session_info(self, user_name: str = None):
        """Helper to get session and base_url in one call"""
        jira_session = self.get_jira_session(user_name)
        return jira_session['session'], jira_session['base_url']
    
    def get_all_boards(self, user_name: str = None):
        """Get all scrum boards from JIRA"""
        try:
            session, base_url = self._get_session_info(user_name)
            url = f"{base_url}/rest/agile/1.0/board"
            response = session.get(url, timeout=10)
            
            if response.status_code == 200:
                boards_data = response.json()
                boards_list = []
                
                for board in boards_data.get('values', []):
                    # Only include scrum boards
                    if board['type'] == 'scrum':
                        boards_list.append({
                            'id': board['id'],
                            'name': board['name'],
                            'type': board['type'],
                            'project_key': board.get('location', {}).get('projectKey', 'Unknown'),
                            'project_name': board.get('location', {}).get('projectName', 'Unknown')
                        })
                
                return {
                    'status': 'success',
                    'boards': boards_list,
                    'total': len(boards_list)
                }
            else:
                print(f"[ERROR] Failed to get boards: HTTP {response.status_code}")
                return {
                    'status': 'error',
                    'message': f'Failed to get boards: HTTP {response.status_code}',
                    'boards': []
                }
        
        except Exception as e:
            print(f"[ERROR] Error getting boards: {str(e)}")
            return {
                'status': 'error',
                'message': f'Error getting boards: {str(e)}',
                'boards': []
            }
    
    def get_sprint_scope_changes(self, board_id, sprint_id, user_name: str = None):
        """
        Get raw scope changes for a sprint (API call only)
    
    Args:
            board_id: Board ID
            sprint_id: Sprint ID
            user_name: Optional user name for session
        
    Returns:
            dict: Raw API response with 'changes' key
        """
        try:
            session, base_url = self._get_session_info(user_name)
            
            url = f"{base_url}/rest/greenhopper/1.0/rapid/charts/scopechangeburndownchart.json"
            params = {
                'rapidViewId': board_id,
                'sprintId': sprint_id,
                'statisticFieldId': 'issueCount_'
            }
            
            response = session.get(url, params=params, timeout=30)
            
            if response.status_code != 200:
                return {
                    'status': 'error',
                    'message': f'API failed: HTTP {response.status_code}'
                }
            
            api_data = response.json()
            
            if 'changes' not in api_data:
                return {
                    'status': 'error',
                    'message': 'No changes data in response'
                }
            
            return {
                'status': 'success',
                'data': api_data
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'message': f'API call failed: {e}'
            }


# ============================================================================
# COLLECTION LAYER - Event Processing
# ============================================================================

def classify_event(change_obj):
    """
    Pre-Classify JIRA change event into readable event type 
    Determines event_type, issue_action, and change_delta from raw API object.
    
    Args:
        change_obj: Raw change object from JIRA API
        
    Returns:
        Dict with classification, or None if event should be skipped
        {
            'event_type': 'Type1-Scope',
            'issue_action': 'added',
            'change_delta': +1,
            'api_added': True,
            'api_column_notDone': None,
            'api_has_statC': False
        }
    """
    
    # Extract raw API fields
    has_added = 'added' in change_obj
    has_column = 'column' in change_obj
    has_statC = 'statC' in change_obj
    
    api_added = change_obj.get('added') if has_added else None
    column = change_obj.get('column', {})
    api_column_notDone = column.get('notDone') if has_column else None
    api_column_done = column.get('done') if has_column else None
    
    # ========================================================================
    # TYPE 1: Pure Scope Change
    # ========================================================================
    if has_added and not has_statC and not has_column:
        return {
            'event_type': 'Type1-Scope',
            'issue_action': 'added' if api_added else 'removed',
            'change_delta': +1 if api_added else -1,
            'api_added': api_added,
            'api_column_notDone': None,
            'api_has_statC': False
        }
    
    # ========================================================================
    # TYPE 2-COMPLETION: Issue moved to Done
    # ========================================================================
    elif has_column and not has_statC:
        if api_column_notDone is False:
            return {
                'event_type': 'Type2-Completion',
                'issue_action': 'completed',
                'change_delta': -1,
                'api_added': None,
                'api_column_notDone': api_column_notDone,
                'api_has_statC': False
            }
        
        # TYPE 2-REOPENED: Issue reopened
        elif api_column_done is False and 'newStatus' in column:
            return {
                'event_type': 'Type2-Reopened',
                'issue_action': 'reopened',
                'change_delta': +1,
                'api_added': None,
                'api_column_notDone': api_column_notDone,
                'api_has_statC': False
            }
        else:
            # Type2-Other: Skip (workflow noise)
            return None
    
    # ========================================================================
    # TYPE 3: Status Transition (Skip)
    # ========================================================================
    elif has_statC and has_column and not has_added:
        # Skip - doesn't affect scope
        return None
    
    # ========================================================================
    # TYPE 4: Mixed (Scope + Status)
    # ========================================================================
    elif has_added and has_statC and has_column:
        return {
                'event_type': 'Type4-Mixed',
                'issue_action': 'added' if api_added else 'removed',
                'change_delta': +1 if api_added else -1,
                'api_added': api_added,
                'api_column_notDone': api_column_notDone,
                'api_has_statC': True
            }
    
    # Unknown/unhandled
    return None


def extract_events_from_sprint(jira_client, sprint_metadata):
    """
    Extract Events from Jira API and Classify each event
    
    Args:
        jira_client: JiraAPIClient instance (for API session)
        sprint_metadata: Dict with sprint info {id, name, dates, board, project}
        
    Returns:
        List of translated and classified events
    """
    
    sprint_id = sprint_metadata['sprint_id']
    sprint_name = sprint_metadata['sprint_name']
    board_id = sprint_metadata['board_id']
    board_name = sprint_metadata['board_name']
    project_name = sprint_metadata['project_name']
    
    # Parse dates
    sprint_start_date = sprint_metadata.get('start_date')
    sprint_end_date = sprint_metadata.get('end_date')
    sprint_complete_date = sprint_metadata.get('complete_date')
    
    if sprint_start_date and isinstance(sprint_start_date, str):
        sprint_start_date = datetime.fromisoformat(sprint_start_date.replace('Z', '+00:00'))
    if sprint_end_date and isinstance(sprint_end_date, str):
        sprint_end_date = datetime.fromisoformat(sprint_end_date.replace('Z', '+00:00'))
    if sprint_complete_date and isinstance(sprint_complete_date, str):
        sprint_complete_date = datetime.fromisoformat(sprint_complete_date.replace('Z', '+00:00'))
    
    is_active = sprint_complete_date is None
    
    print(f"  Processing: {sprint_name} (ID: {sprint_id})")
    
    # ========================================================================
    # API CALL: Get raw scope changes (using JiraAPIClient)
    # ========================================================================
    api_response = jira_client.get_sprint_scope_changes(board_id, sprint_id)
    
    if api_response['status'] != 'success':
        print(f"    [ERROR] {api_response['message']}")
        return []
    
    api_data = api_response['data']
    
    # ========================================================================
    # PARSE & CLASSIFY EVENTS
    # ========================================================================
    events = []
    event_counter = 0
    
    for timestamp_str, change_list in api_data['changes'].items():
        timestamp_ms = int(timestamp_str)
        event_datetime = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        
        for change_obj in change_list:
            if not isinstance(change_obj, dict) or 'key' not in change_obj:
                continue
            
            issue_key = change_obj['key']
            
            # Classify event (using classify_event function)
            classification = classify_event(change_obj)
            
            if classification is None:
                # Skip events that don't affect scope
                continue
            
            # Build event row (16 columns schema - no event_id)
            event = {
                'event_datetime': event_datetime,
                'issue_key': issue_key,
                'event_type': classification['event_type'],
                'issue_action': classification['issue_action'],
                'change_delta': classification['change_delta'],
                'sprint_id': sprint_id,
                'sprint_name': sprint_name,
                'sprint_start_date': sprint_start_date,
                'sprint_end_date': sprint_end_date,
                'sprint_complete_date': sprint_complete_date,
                'is_sprint_active': is_active,
                'project_name': project_name,
                'board_name': board_name,
                'api_added': classification['api_added'],
                'api_column_notDone': classification['api_column_notDone'],
                'api_has_statC': classification['api_has_statC']
            }
            
            events.append(event)
    
    print(f"    [OK] Extracted {len(events)} events")
    return events


# ============================================================================
# COLLECTION LAYER - Parquet File Management
# ============================================================================

def read_tracking_file():
    """
    Read sprints.parquet tracking file from S3 to find closed sprints
    
    Returns:
        List of closed sprint IDs to skip fetching (empty list on first run)
    """
    # Download tracking file from S3
    df = read_parquet_from_s3(S3_KEY_SPRINTS)
    
    if df is None:
        # First run - no tracking file in S3 yet
        print("[Tracking] First run - no tracking file found in S3, will fetch all sprints")
        return []
    
    # Get closed sprints
    closed_sprints = df[df['status'] == 'closed']['sprint_id'].tolist()
    print(f"[Tracking] Found {len(closed_sprints)} closed sprints to skip")
    return closed_sprints


def update_tracking_file(all_sprints):
    """
    Write/update sprints.parquet to S3 with latest sprint statuses
    
    OPTIMIZED: Only updates active/new sprints, preserves closed sprint timestamps
    
    Args:
        all_sprints: List of sprint dicts from API with current status
    """
    # Download existing tracking file from S3
    existing_df = read_parquet_from_s3(S3_KEY_SPRINTS)
    
    if existing_df is None:
        # First run - no tracking file in S3 yet
        existing_df = pd.DataFrame(columns=['sprint_id', 'sprint_name', 'status', 'last_updated_at'])
        print("[Tracking] First run - no existing file in S3")
    
    # Keep closed sprints unchanged (preserve their last_updated timestamps)
    if not existing_df.empty:
        closed_df = existing_df[existing_df['status'] == 'closed'].copy()
        closed_sprint_ids_in_file = set(closed_df['sprint_id'].values)
    else:
        closed_df = pd.DataFrame(columns=['sprint_id', 'sprint_name', 'status', 'last_updated_at'])
        closed_sprint_ids_in_file = set()
    
    # Build data for active/new sprints only
    active_data = []
    current_timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    
    for sprint in all_sprints:
        sprint_id = sprint['sprint_id']
        
        # Determine status
        api_state = sprint.get('state', '').lower()
        status = 'active' if api_state == 'active' else 'closed'
        
        # Only update if:
        # 1. It's active (status might change)
        # 2. It's new (not in existing file)
        # 3. Status changed from active to closed (needs final update)
        is_new = sprint_id not in existing_df['sprint_id'].values if not existing_df.empty else True
        was_active = sprint_id not in closed_sprint_ids_in_file
        
        if status == 'active' or is_new or (status == 'closed' and was_active):
            active_data.append({
                'sprint_id': sprint_id,
                'sprint_name': sprint['sprint_name'],
                'status': status,
                'last_updated_at': current_timestamp
            })
    
    # Convert to DataFrame
    active_df = pd.DataFrame(active_data)
    
    # Merge: Keep closed sprints + add/update active sprints
    final_df = pd.concat([closed_df, active_df], ignore_index=True)
    
    # Remove duplicates (in case sprint changed from active to closed)
    # Keep the newer entry (active_df) when duplicates exist
    final_df = final_df.drop_duplicates(subset=['sprint_id'], keep='last')
    
    # Sort by sprint_id for consistency
    final_df = final_df.sort_values('sprint_id').reset_index(drop=True)
    
    # 4-COLUMN TRACKING SCHEMA
    schema = pa.schema([
        ('sprint_id', pa.int64()),
        ('sprint_name', pa.string()),
        ('status', pa.string()),
        ('last_updated_at', pa.string())
    ])
    
    # Upload to S3
    write_parquet_to_s3(final_df, S3_KEY_SPRINTS, schema=schema)
    
    print(f"[Tracking] Updated {len(active_df)} sprints, preserved {len(closed_df)} closed sprints")
    print(f"[Tracking] Total sprints in S3: {len(final_df)}")


def upsert_sprint_events(new_events, closed_sprint_ids):
    """
    Update sprint_events.parquet in S3 with new data using DELETE+INSERT logic
    
    Logic:
    - KEEP: Events for closed sprints (unchanged)
    - DELETE+INSERT: Events for active/new sprints (replace with fresh data)
    
    Args:
        new_events: List of event dicts from API (fresh data)
        closed_sprint_ids: List of sprint IDs that are closed (don't touch)
    """
    # Download existing events from S3
    existing_df = read_parquet_from_s3(S3_KEY_EVENTS)
    
    if existing_df is None:
        # First run - no existing file in S3
        keep_df = pd.DataFrame()
        print("[Upsert] First run - no existing events file in S3")
    else:
        keep_df = existing_df[existing_df['sprint_id'].isin(closed_sprint_ids)]
        print(f"[Upsert] Keeping {len(keep_df)} events from {len(closed_sprint_ids)} closed sprints")
    
    # INSERT: New events from API
    new_df = pd.DataFrame(new_events)
    print(f"[Upsert] Adding {len(new_df)} new events")
    
    # CONCAT: merge both dataframes
    final_df = pd.concat([keep_df, new_df], ignore_index=True)
    
    
    # Write with schema
    schema = pa.schema([
     
        ('event_datetime', pa.timestamp('ms')),
        ('issue_key', pa.string()),
        ('event_type', pa.string()),
        ('issue_action', pa.string()),
        ('change_delta', pa.int32()),
        
     
        ('sprint_id', pa.int64()),
        ('sprint_name', pa.string()),
        ('sprint_start_date', pa.timestamp('ms')),
        ('sprint_end_date', pa.timestamp('ms')),
        pa.field('sprint_complete_date', pa.timestamp('ms'), nullable=True),
        ('is_sprint_active', pa.bool_()),
        ('project_name', pa.string()),
        ('board_name', pa.string()),
        
     
        pa.field('api_added', pa.bool_(), nullable=True),
        pa.field('api_column_notDone', pa.bool_(), nullable=True),
        pa.field('api_has_statC', pa.bool_())
    ])
    
    # Upload to S3
    write_parquet_to_s3(final_df, S3_KEY_EVENTS, schema=schema)


# ============================================================================
# AWS Lambda Handler
# ============================================================================

def lambda_handler(event, context):
    """
    AWS Lambda handler for JIRA event collection
    
    Triggered by: EventBridge scheduled rule
    
    Returns:
        dict: Response with statusCode and body
    """
    print(f"[Lambda] JIRA Event Collection started at: {datetime.now().isoformat()}")
    print(f"[Lambda] S3 Bucket: {S3_BUCKET}")
    
    try:
        # Initialize JIRA API client
        jira_client = JiraAPIClient()
        
        # ====================================================================
        # STEP 1: Read tracking file from S3 (find closed sprints to skip)
        # ====================================================================
        print("\nStep 1: Reading tracking file from S3...")
        closed_sprint_ids = read_tracking_file()
        
        # ====================================================================
        # STEP 2: Get all boards
        # ====================================================================
        print("\nStep 2: Fetching boards...")
        boards_result = jira_client.get_all_boards()
        
        if boards_result['status'] != 'success':
            print("[ERROR] Failed to fetch boards")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': 'Failed to fetch boards'})
            }
        
        boards = boards_result['boards']
        print(f"[OK] Found {len(boards)} scrum boards")
        
        # ====================================================================
        # STEP 3: Get ALL sprints for each board (active + closed)
        # ====================================================================
        print("\nStep 3: Fetching all sprints...")
        
        all_sprints = []
        seen_sprint_ids = set()  
        
        for board in boards:
            session, base_url = jira_client._get_session_info()
            url = f"{base_url}/rest/agile/1.0/board/{board['id']}/sprint"
            
            try:
                response = session.get(url, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    sprints = data.get('values', [])
                    
                    for sprint in sprints:
                        sprint_id = sprint['id']
                        
                        # prevent duplicated sprint ids
                        if sprint_id in seen_sprint_ids:
                            continue
                        
                        # Filter out zombie sprints (active > 40 days without completion)
                        sprint_state = sprint.get('state', '').lower()
                        STALE_DAYS = 40
                        start_iso = sprint.get('startDate')
                        complete_iso = sprint.get('completeDate')
                        
                        # Only check zombie filter for active sprints
                        if sprint_state == 'active' and start_iso and not complete_iso:
                            try:
                                start_dt = datetime.fromisoformat(start_iso.replace('Z', '+00:00'))
                                if (datetime.now(timezone.utc) - start_dt).days > STALE_DAYS:
                                    print(f"  Skipping zombie sprint: {sprint['name']} (active > {STALE_DAYS} days)")
                                    continue
                            except Exception:
                                pass
                        
                        seen_sprint_ids.add(sprint_id)
                        
                        sprint_meta = {
                            'sprint_id': sprint_id,
                            'sprint_name': sprint['name'],
                            'board_id': board['id'],
                            'board_name': board['name'],
                            'project_name': board['project_name'],
                            'start_date': sprint.get('startDate'),
                            'end_date': sprint.get('endDate'),
                            'complete_date': sprint.get('completeDate'),
                            'state': sprint.get('state')
                        }
                        all_sprints.append(sprint_meta)
                    
                    print(f"  {board['name']}: {len(sprints)} sprints")
            except Exception as e:
                print(f"  [ERROR] Failed to fetch sprints for {board['name']}: {e}")
        
        if not all_sprints:
            print("[WARN] No sprints found")
            return {
                'statusCode': 200,
                'body': json.dumps({'message': 'No sprints found'})
            }
        
        # ====================================================================
        # STEP 4: Filter - Only fetch events for active/new sprints
        # ====================================================================
        print("\nStep 4: Filtering sprints to fetch...")
        
        sprints_to_fetch = []
        skipped_count = 0
        
        for sprint_meta in all_sprints:
            if sprint_meta['sprint_id'] in closed_sprint_ids:
                # Already closed in tracking file → SKIP
                skipped_count += 1
                continue
            else:
                # New or active sprint → FETCH
                sprints_to_fetch.append(sprint_meta)
        
        print(f"[OK] Will fetch {len(sprints_to_fetch)} sprints (skipped {skipped_count} closed)")
        
        # ====================================================================
        # STEP 5: Extract events from filtered sprints (API calls happen here)
        # ====================================================================
        print("\nStep 5: Extracting events from sprints...")
        
        all_events = []
        
        for sprint_meta in sprints_to_fetch:
            sprint_events = extract_events_from_sprint(jira_client, sprint_meta)
            all_events.extend(sprint_events)
        
        if not all_events:
            print("[WARN] No events extracted")
            return {
                'statusCode': 200,
                'body': json.dumps({'message': 'No events extracted'})
            }
        
        # ====================================================================
        # STEP 6: Upsert events to S3 (DELETE+INSERT logic)
        # ====================================================================
        print("\nStep 6: Upserting sprint_events.parquet to S3...")
        
        try:
            upsert_sprint_events(all_events, closed_sprint_ids)
        except Exception as e:
            print(f"[ERROR] Failed to upsert events to S3: {e}")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': f'Failed to upsert events: {str(e)}'})
            }
        
        # ====================================================================
        # STEP 7: Update tracking file in S3 (save sprint statuses)
        # ====================================================================
        print("\nStep 7: Updating sprints.parquet tracking file in S3...")
        
        try:
            update_tracking_file(all_sprints)
        except Exception as e:
            print(f"[ERROR] Failed to update tracking file in S3: {e}")
            return {
                'statusCode': 500,
                'body': json.dumps({'error': f'Failed to update tracking: {str(e)}'})
            }
        
        # Summary
        print("\n" + "=" * 70)
        print("COLLECTION COMPLETE")
        print("=" * 70)
        print(f"Total sprints in system: {len(all_sprints)}")
        print(f"Sprints fetched (new/active): {len(sprints_to_fetch)}")
        print(f"Sprints skipped (closed): {skipped_count}")
        print(f"Events collected: {len(all_events)}")
        print(f"S3 Bucket: s3://{S3_BUCKET}")
        print("=" * 70)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'JIRA collection successful',
                'total_sprints': len(all_sprints),
                'sprints_fetched': len(sprints_to_fetch),
                'sprints_skipped': skipped_count,
                'events_collected': len(all_events),
                'bucket': S3_BUCKET
            })
        }
    
    except Exception as e:
        print(f"[Lambda ERROR] Collection failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
