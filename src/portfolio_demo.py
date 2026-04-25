import os
from datetime import datetime, timedelta, timezone

import pandas as pd


PORTFOLIO_OFFLINE_MODE = os.getenv("PORTFOLIO_OFFLINE_MODE", "1").strip().lower() not in {
    "0",
    "false",
    "off",
    "no",
}
PORTFOLIO_MODE_LABEL = "Portfolio Demo Data"


DEMO_ACCOUNTS = [
    {"name": "Retail Platform", "account_id": "111122223333", "regions": ["ap-southeast-1", "ap-southeast-2"]},
    {"name": "Payments Platform", "account_id": "222233334444", "regions": ["ap-southeast-1"]},
    {"name": "Core Services", "account_id": "333344445555", "regions": ["ap-southeast-1", "ap-southeast-5"]},
    {"name": "Partner Integrations", "account_id": "444455556666", "regions": ["ap-southeast-1"]},
    {"name": "Customer Analytics", "account_id": "555566667777", "regions": ["ap-southeast-5"]},
    {"name": "Operations Hub", "account_id": "666677778888", "regions": ["ap-southeast-1"]},
    {"name": "Sandbox Lab", "account_id": "777788889999", "regions": ["ap-southeast-1"]},
]


def _account_seed(account_name: str) -> int:
    return sum(ord(char) for char in account_name)


def _add_months(dt: datetime, months: int) -> datetime:
    year = dt.year + ((dt.month - 1 + months) // 12)
    month = ((dt.month - 1 + months) % 12) + 1
    return dt.replace(year=year, month=month, day=1)


def _month_points(start: datetime, count: int):
    return [_add_months(start, offset) for offset in range(count)]


def _daily_points(start: datetime, count: int):
    return [start + timedelta(days=offset) for offset in range(count)]


def _series_amounts(account_name: str, count: int, high_variance: bool = False):
    seed = _account_seed(account_name)
    base = 2400 + (seed % 1800)
    slope = 75 + (seed % 65)
    variance = 260 if high_variance else 170
    values = []
    for index in range(count):
        wave = ((index % 3) - 1) * variance
        step = ((seed // 7) + index * 19) % 90
        amount = max(500, base + slope * index + wave + step)
        values.append(round(float(amount), 2))
    return values


def get_demo_account_records():
    return [
        {
            "name": account["name"],
            "account_id": account["account_id"],
            "regions": list(account["regions"]),
        }
        for account in DEMO_ACCOUNTS
    ]


def get_demo_ec2_accounts():
    accounts = {}
    for account in DEMO_ACCOUNTS:
        for region in account["regions"]:
            account_region_key = f"{account['name']} ({region})"
            accounts[account_region_key] = {
                "access_key": "demo-access-key",
                "secret_key": "demo-secret-key",
                "region": region,
                "account_id": account["account_id"],
            }
    return accounts


def get_demo_ec2_instances(account_name: str):
    region = account_name.split("(")[-1].rstrip(")") if "(" in account_name else "ap-southeast-1"
    base_name = account_name.split(" (")[0]
    seed = _account_seed(account_name)
    now = datetime.now(timezone.utc)
    instance_types = ["t3.micro", "t3.small", "m6i.large"]
    states = ["running", "running", "stopped"]
    environments = ["Production", "Staging", "Development"]
    schedules = ["24x7", "Office Hours", None]

    instances = []
    for index in range(3):
        instance_id = f"i-{seed:08x}{index + 1:02d}"
        is_running = states[index] == "running"
        instances.append(
            {
                "InstanceId": instance_id[:19],
                "InstanceType": instance_types[index],
                "State": states[index],
                "LaunchTime": now - timedelta(days=(seed % 11) + 4 + index * 9),
                "Platform": "linux" if index != 1 else "windows",
                "PublicIpAddress": f"52.220.{(seed + index) % 200}.{40 + index}" if is_running else "N/A",
                "PrivateIpAddress": f"10.{(seed % 40) + 10}.{index + 1}.15",
                "VpcId": f"vpc-{seed:08x}"[:12],
                "SubnetId": f"subnet-{seed + index:08x}"[:15],
                "Account": account_name,
                "Region": region,
                "Name": f"{base_name.lower().replace(' ', '-')}-{['api', 'worker', 'batch'][index]}",
                "Environment": environments[index],
                "Project": base_name,
                "Schedule": schedules[index],
            }
        )
    return instances


def get_demo_cost_data(
    account_name: str,
    time_period: str = "6month",
    custom_start_date: str = None,
    custom_end_date: str = None,
    granularity: str = "MONTHLY",
    grid_view: bool = False,
):
    now = datetime.now()
    use_daily = time_period == "1month" or (time_period == "custom" and granularity == "DAILY")

    if time_period == "custom" and custom_start_date and custom_end_date:
        start_date = datetime.strptime(custom_start_date, "%Y-%m-%d")
        end_date = datetime.strptime(custom_end_date, "%Y-%m-%d")
        if use_daily:
            points = _daily_points(start_date, max(1, (end_date - start_date).days + 1))
            labels = [point.strftime("%b %d") for point in points]
        else:
            month_start = start_date.replace(day=1)
            month_count = max(1, (end_date.year - month_start.year) * 12 + end_date.month - month_start.month + 1)
            points = _month_points(month_start, month_count)
            labels = [point.strftime("%Y-%m") for point in points]
        period_type = "custom"
        period_label = f"{custom_start_date} to {custom_end_date}"
    elif time_period == "1month":
        start_date = now - timedelta(days=29)
        points = _daily_points(start_date, 30)
        labels = [point.strftime("%b %d") for point in points]
        period_type = "1month"
        period_label = f"{points[0].strftime('%Y-%m-%d')} to {points[-1].strftime('%Y-%m-%d')}"
    elif time_period == "yeartodate":
        start_date = now.replace(month=1, day=1)
        month_count = max(1, now.month)
        points = _month_points(start_date, month_count)
        labels = [point.strftime("%Y-%m") for point in points]
        period_type = "yeartodate"
        period_label = f"{start_date.strftime('%Y-%m-%d')} to {now.strftime('%Y-%m-%d')}"
    else:
        start_date = _add_months(now.replace(day=1), -5)
        points = _month_points(start_date, 6)
        labels = [point.strftime("%Y-%m") for point in points]
        period_type = "6month"
        period_label = f"{points[0].strftime('%Y-%m-%d')} to {points[-1].strftime('%Y-%m-%d')}"

    monthly_data = [
        {"date": label, "amount": amount}
        for label, amount in zip(labels, _series_amounts(account_name, len(labels), high_variance=use_daily))
    ]
    total_cost = round(sum(item["amount"] for item in monthly_data), 2)
    average_cost = round(total_cost / len(monthly_data), 2) if monthly_data else 0.0

    message_prefix = {
        "6month": "6-Month Total",
        "1month": "Last 30 Days",
        "yeartodate": "Year to Date",
        "custom": "Custom Range",
    }[period_type]
    chart_title = {
        "6month": f"{account_name} - 6 Month Cost Breakdown",
        "1month": f"{account_name} - Last 30 Days",
        "yeartodate": f"{account_name} - Year to Date Cost Breakdown",
        "custom": f"{account_name} - Custom Range",
    }[period_type]

    result = {
        "status": "success",
        "account": account_name,
        "message": f"{message_prefix}: ${total_cost:.2f}",
        "total_cost": total_cost,
        "average_cost": average_cost,
        "period": period_label,
        "period_type": period_type,
        "chart_title": chart_title,
        "currency": "USD",
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "monthly_data": monthly_data,
        "actual_months": len(monthly_data),
        "granularity": "DAILY" if use_daily else "MONTHLY",
    }

    if period_type == "custom" and custom_start_date and custom_end_date:
        result["date_span_days"] = max(
            1,
            (datetime.strptime(custom_end_date, "%Y-%m-%d") - datetime.strptime(custom_start_date, "%Y-%m-%d")).days + 1,
        )

    if grid_view and period_type == "6month":
        result["message"] = f"6-Month Total: ${total_cost:.2f}"

    return result


def get_demo_active_sprints():
    now = datetime.now(timezone.utc)
    return [
        {
            "sprint_id": 801,
            "sprint_name": "Payments Sprint 24",
            "project_name": "Payments Platform",
            "board_name": "Payments Board",
            "sprint_start_date": now - timedelta(days=8),
            "sprint_end_date": now + timedelta(days=5),
            "sprint_complete_date": None,
            "status": "active",
        },
        {
            "sprint_id": 802,
            "sprint_name": "Platform Sprint 18",
            "project_name": "Core Services",
            "board_name": "Platform Board",
            "sprint_start_date": now - timedelta(days=12),
            "sprint_end_date": now - timedelta(days=1),
            "sprint_complete_date": None,
            "status": "active",
        },
        {
            "sprint_id": 803,
            "sprint_name": "Checkout Sprint 11",
            "project_name": "Retail Platform",
            "board_name": "Checkout Board",
            "sprint_start_date": now - timedelta(days=10),
            "sprint_end_date": now - timedelta(days=1),
            "sprint_complete_date": now - timedelta(days=2),
            "status": "active",
        },
    ]


def get_demo_sprint_burndown(sprint_id: int):
    sprint_map = {sprint["sprint_id"]: sprint for sprint in get_demo_active_sprints()}
    sprint = sprint_map[sprint_id]
    start_date = pd.to_datetime(sprint["sprint_start_date"])
    end_date = pd.to_datetime(sprint["sprint_end_date"])
    x_axis = []
    cursor = start_date.date()
    while cursor <= end_date.date():
        x_axis.append(cursor.strftime("%b %d"))
        cursor += timedelta(days=1)

    demo_lines = {
        801: [36, 35, 33, 31, 27, 26, 24, 20, 18, 16, 13, 10, 8, 6],
        802: [28, 28, 27, 25, 24, 24, 23, 22, 21, 21, 20, 19],
        803: [18, 16, 14, 13, 11, 9, 7, 5, 4, 2],
    }
    actual_line = demo_lines[sprint_id]
    initial_scope = actual_line[0]
    ideal_line = []
    for index in range(len(x_axis)):
        progress = index / (len(x_axis) - 1) if len(x_axis) > 1 else 0
        ideal_line.append(round(max(0, initial_scope * (1 - progress)), 1))

    return {
        "status": "success",
        "sprint_id": sprint_id,
        "sprint_name": sprint["sprint_name"],
        "project_name": sprint["project_name"],
        "board_name": sprint["board_name"],
        "sprint_start_date": sprint["sprint_start_date"],
        "sprint_end_date": sprint["sprint_end_date"],
        "sprint_complete_date": sprint["sprint_complete_date"],
        "initial_scope": initial_scope,
        "final_scope": actual_line[-1],
        "chart_data": {
            "x_axis": x_axis,
            "x_positions": list(range(len(actual_line))),
            "actual_line": actual_line,
            "ideal_line": ideal_line,
            "is_overdue": sprint["sprint_complete_date"] is None and sprint["sprint_end_date"] < datetime.now(timezone.utc),
        },
    }


def get_demo_vulnerability_data(account_id: str = None):
    repo_sets = {
        "111122223333": ["retail-api", "retail-web", "checkout-worker"],
        "222233334444": ["payments-api", "payments-admin", "settlement-batch"],
        "333344445555": ["core-auth", "core-ledger", "core-portal"],
        "444455556666": ["partner-bff", "partner-sync", "partner-reporting"],
        "555566667777": ["analytics-api", "analytics-ml", "analytics-dashboard"],
        "666677778888": ["ops-core", "ops-callback", "ops-jobs"],
        "777788889999": ["sandbox-storefront", "sandbox-catalog", "sandbox-worker"],
    }
    repos = repo_sets.get(account_id or "", ["portfolio-api", "portfolio-worker", "portfolio-web"])

    severity_templates = [
        ("CRITICAL", 9.6, "CVE-2025-11001"),
        ("HIGH", 8.4, "CVE-2025-22114"),
        ("HIGH", 7.8, "CVE-2025-33409"),
        ("MEDIUM", 6.5, "CVE-2024-45612"),
        ("LOW", 3.4, "CVE-2023-11209"),
        ("INFORMATIONAL", 0.0, "CVE-2022-00001"),
    ]

    rows = []
    for repo_index, repo_name in enumerate(repos):
        for severity_index, (severity, score, cve_id) in enumerate(severity_templates):
            if repo_index == 2 and severity == "INFORMATIONAL":
                continue
            package_name = ["openssl", "glibc", "busybox", "curl", "nginx", "python"][severity_index]
            rows.append(
                {
                    "Resource ID": f"arn:aws:ecr:ap-southeast-1:{account_id or '000000000000'}:repository/{repo_name}/sha256:{repo_index}{severity_index}abc",
                    "Vulnerability Id": cve_id,
                    "Severity": severity,
                    "Affected Packages": package_name,
                    "Inspector Score": score,
                    "Reference Urls": f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                    "Container Image Tags": f"prod-2026.{repo_index + 1}, latest",
                }
            )

    return pd.DataFrame(rows)
