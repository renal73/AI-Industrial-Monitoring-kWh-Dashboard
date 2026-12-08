def quality_rows(db):
    """Alias so the worker and routes share one import path."""
    from app.services.power_quality import quality_rows as _rows

    return _rows(db)
