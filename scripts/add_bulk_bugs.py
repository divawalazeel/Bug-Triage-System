from pathlib import Path
import csv

TEMPLATES = [
    {
        "team": "UI Team",
        "title": "Modal layout shifts on viewport change #{id}",
        "description": "Switching from portrait to landscape on {device} causes the checkout modal to clip buttons. Observed in build {build} when width hits {width}px and profile {profile} loads."
    },
    {
        "team": "UI Team",
        "title": "Hover tooltip overlaps form labels #{id}",
        "description": "Tooltip for the help icon obscures the email label on locale {locale}. Happens in release {release} with theme profile {profile}."
    },
    {
        "team": "Backend Team",
        "title": "Rate limiter fails open for {api}",
        "description": "Downstream service allows unlimited calls when Redis shard {cluster} is unavailable. Logs reference request id #{id} in environment {env}."
    },
    {
        "team": "Backend Team",
        "title": "Async job {job} stuck in retry loop",
        "description": "Background processor keeps retrying payload #{id} because poison messages are not quarantined. Detected in region {region} with queue {queue}."
    },
    {
        "team": "Database Team",
        "title": "Partition statistics stale on cluster {cluster}",
        "description": "Query planner chooses a nested loop join for shipment reports after stats age past {duration} hours. Snapshot captured for ticket #{id}."
    },
    {
        "team": "Database Team",
        "title": "Migration {id} locks orders table",
        "description": "Rolling out migration {id} holds an exclusive lock for {duration} minutes on table orders when running in {env}."
    },
    {
        "team": "Security Team",
        "title": "OAuth scope {component} exposed",
        "description": "Client credentials grant issues tokens with admin scope when partner flag is set. Discovered during audit batch #{id}."
    },
    {
        "team": "Security Team",
        "title": "Audit trail hashing disabled on {service}",
        "description": "Event pipeline skips message signing when running in {region} due to misconfigured secret rotation at {build}."
    },
    {
        "team": "DevOps Team",
        "title": "Canary deployment for {service} fails health check",
        "description": "Canary pods report readiness probe 503 after {count} minutes because config map {component} is missing. Seen in cluster {cluster}."
    },
    {
        "team": "DevOps Team",
        "title": "Terraform drift detected on {region} resources",
        "description": "Nightly drift detection flags {count} resources out of sync for workspace #{id}. State file references build {build}."
    },
    {
        "team": "Mobile Team",
        "title": "Android {device} deep link not handled",
        "description": "Opening marketing deep links resumes the app to a blank screen on {device}. Occurs on version {version} with locale {locale}."
    },
    {
        "team": "Mobile Team",
        "title": "iOS offline cache stale after resume #{id}",
        "description": "Returning from airplane mode keeps showing cached dashboard because sync job {job} does not trigger on resume event."
    },
    {
        "team": "Analytics Team",
        "title": "Event pipeline duplicates topic {topic}",
        "description": "Kafka consumer group resets offset when worker restarts, duplicating {count} events per cycle in dataset {dataset}."
    },
    {
        "team": "Analytics Team",
        "title": "Dashboard {dataset} timezone mismatch",
        "description": "Business metrics display in UTC instead of user timezone for region {region} after release {release}."
    },
    {
        "team": "QA Team",
        "title": "Regression plan missing coverage for scenario #{id}",
        "description": "Checkout smoke suite skips negative test cases when fixture {component} is disabled in environment {env}."
    },
    {
        "team": "QA Team",
        "title": "Acceptance script {job} fails data reset",
        "description": "Nightly acceptance job {job} leaves residue data in dataset {dataset}, causing next run to abort at step {count}."
    },
    {
        "team": "UI Team",
        "title": "Icon sprite missing retina asset #{id}",
        "description": "Retina displays render blurry icons because sprite sheet variant {profile} was not generated during build {build}."
    },
    {
        "team": "Backend Team",
        "title": "Webhook callback {api} returns 410",
        "description": "Partners receive HTTP 410 when retrying webhook {api} because subscription cleanup runs after {duration} minutes instead of {threshold}."
    },
    {
        "team": "Database Team",
        "title": "Temporary table cleanup skipped for job {job}",
        "description": "Temp tables accumulate in schema analytics_tmp when job {job} aborts on batch #{id}. Requires manual vacuum on region {region}."
    },
    {
        "team": "Security Team",
        "title": "CSP missing directive for asset {component}",
        "description": "Content Security Policy lacks img-src for CDN asset {component}, triggering violation reports in environment {env}."
    }
]

ALL_VALUES = {
    "env_list": ["prod", "stage", "qa", "dev"],
    "region_list": ["us-east-1", "eu-west-1", "ap-south-1", "us-west-2"],
    "device_list": ["Pixel 6", "iPhone 14", "Galaxy S22", "iPad Pro", "Surface Duo"],
    "locale_list": ["en-US", "fr-FR", "es-ES", "de-DE", "ja-JP", "ar-SA"],
}

def main(count: int = 1000) -> None:
    path = Path("data/bugs.csv")
    if not path.exists():
        raise FileNotFoundError(path)

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        existing_ids = [int(row["bug_id"]) for row in reader if row.get("bug_id")]  # skip blanks

    if not existing_ids:
        raise ValueError("No existing bug IDs found; cannot determine start index.")

    start_id = max(existing_ids)

    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        for i in range(count):
            template = TEMPLATES[i % len(TEMPLATES)]
            bug_id = start_id + i + 1
            values = {
                "id": bug_id,
                "build": f"2024.{100 + (i % 50)}",
                "width": 280 + 20 * (i % 10),
                "profile": f"profile-{i % 12}",
                "release": f"v{2 + (i % 5)}.{i % 9}.{i % 3}",
                "env": ALL_VALUES["env_list"][i % len(ALL_VALUES["env_list"])],
                "region": ALL_VALUES["region_list"][i % len(ALL_VALUES["region_list"])],
                "dataset": f"dataset-{i % 40}",
                "service": f"service-{i % 30}",
                "job": f"job-{i % 25}",
                "component": f"component-{i % 35}",
                "locale": ALL_VALUES["locale_list"][i % len(ALL_VALUES["locale_list"])],
                "device": ALL_VALUES["device_list"][i % len(ALL_VALUES["device_list"])],
                "threshold": 60 + (i % 40),
                "count": 2 + (i % 10),
                "duration": 5 + (i % 20),
                "version": f"{1 + (i % 4)}.{i % 7}.{i % 5}",
                "api": f"/api/v1/resource/{i % 60}",
                "queue": f"queue-{i % 18}",
                "topic": f"topic-{i % 22}",
                "cluster": f"cluster-{i % 16}",
            }
            title = template["title"].format_map(values)
            description = template["description"].format_map(values)
            writer.writerow([bug_id, title, description, template["team"]])


if __name__ == "__main__":
    main()
