"""Storage analytics aggregation service."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from app.models.activity_log import ActivityLog
from app.models.file_metadata import FileMetadata
from app.models.folder import Folder
from app.models.user import User
from app.utils.file_helpers import format_bytes


def build_user_analytics(user: User, default_quota_mb: int = 100) -> dict:
    """Compute real-time storage metrics, breakdowns, and trends for a user."""
    files = FileMetadata.query.filter_by(user_id=user.id).all()
    folder_count = Folder.query.filter_by(user_id=user.id).count()

    used_bytes = sum(int(f.size_bytes or 0) for f in files)
    quota_bytes = user.get_quota_bytes(default_quota_mb)
    remaining_bytes = max(quota_bytes - used_bytes, 0)
    usage_percent = round((used_bytes / quota_bytes) * 100, 2) if quota_bytes > 0 else 0.0
    total_downloads = sum(int(f.download_count or 0) for f in files)

    # Category distribution (count & bytes)
    cat_counts: dict[str, int] = defaultdict(int)
    cat_bytes: dict[str, int] = defaultdict(int)
    for f in files:
        cat_counts[f.category] += 1
        cat_bytes[f.category] += int(f.size_bytes or 0)

    categories_sorted = sorted(cat_bytes.items(), key=lambda item: item[1], reverse=True)
    distribution = [
        {
            "category": cat,
            "count": cat_counts[cat],
            "size_bytes": size,
            "size_formatted": format_bytes(size),
            "percent": round((size / used_bytes) * 100, 1) if used_bytes > 0 else 0.0,
        }
        for cat, size in categories_sorted
    ]

    # 14-day upload & cumulative usage trend
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    day_keys = [d.isoformat() for d in days]
    upload_counts_by_day = {k: 0 for k in day_keys}
    upload_bytes_by_day = {k: 0 for k in day_keys}
    download_counts_by_day = {k: 0 for k in day_keys}

    baseline_bytes = 0
    window_start = days[0]
    for f in files:
        f_date = f.uploaded_at.date() if f.uploaded_at else today
        if f_date < window_start:
            baseline_bytes += int(f.size_bytes or 0)
        else:
            key = f_date.isoformat()
            if key in upload_counts_by_day:
                upload_counts_by_day[key] += 1
                upload_bytes_by_day[key] += int(f.size_bytes or 0)

    download_logs = ActivityLog.query.filter(
        ActivityLog.user_id == user.id,
        ActivityLog.action == "DOWNLOAD",
        ActivityLog.created_at >= datetime.combine(window_start, datetime.min.time(), tzinfo=timezone.utc),
    ).all()
    for log in download_logs:
        d_key = log.created_at.date().isoformat()
        if d_key in download_counts_by_day:
            download_counts_by_day[d_key] += 1

    cumulative_mb = []
    running = baseline_bytes
    for k in day_keys:
        running += upload_bytes_by_day[k]
        cumulative_mb.append(round(running / (1024 * 1024), 3))

    # Top downloaded files & recent uploads
    recent_uploads = (
        FileMetadata.query.filter_by(user_id=user.id)
        .order_by(FileMetadata.uploaded_at.desc())
        .limit(6)
        .all()
    )
    top_downloaded = (
        FileMetadata.query.filter_by(user_id=user.id)
        .order_by(FileMetadata.download_count.desc(), FileMetadata.uploaded_at.desc())
        .limit(5)
        .all()
    )
    recent_activity = (
        ActivityLog.query.filter_by(user_id=user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "summary": {
            "total_files": len(files),
            "total_folders": folder_count,
            "used_bytes": used_bytes,
            "used_formatted": format_bytes(used_bytes),
            "quota_bytes": quota_bytes,
            "quota_formatted": format_bytes(quota_bytes),
            "remaining_bytes": remaining_bytes,
            "remaining_formatted": format_bytes(remaining_bytes),
            "usage_percent": min(usage_percent, 100.0),
            "total_downloads": total_downloads,
        },
        "distribution": distribution,
        "trends": {
            "labels": [d.strftime("%b %d") for d in days],
            "upload_counts": [upload_counts_by_day[k] for k in day_keys],
            "download_counts": [download_counts_by_day[k] for k in day_keys],
            "cumulative_mb": cumulative_mb,
        },
        "recent_uploads": [f.to_dict() for f in recent_uploads],
        "top_downloaded": [f.to_dict() for f in top_downloaded],
        "recent_activity": [a.to_dict() for a in recent_activity],
    }
