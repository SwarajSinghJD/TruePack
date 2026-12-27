from pathlib import Path

from django.db import migrations


VIEWS = (
    "truepack_platform_overview", "truepack_breed_demand", "truepack_category_demand",
    "truepack_geographic_demand", "truepack_funnels", "truepack_weekly_retention",
    "truepack_review_growth", "truepack_rating_distribution", "truepack_provider_response_rates",
    "truepack_rating_patterns", "truepack_campaign_performance",
)


def seed_plans(apps, schema_editor):
    plans = apps.get_model("monetization", "SubscriptionPlan").objects.using(schema_editor.connection.alias)
    plans.get_or_create(code="basic", defaults={"name": "Basic"})
    plans.get_or_create(code="growth", defaults={
        "name": "Growth (simulation)", "monthly_price_paise": 99900, "additional_listings": 5,
        "promotion_credits": 200, "enhanced_profile": True, "inquiry_tools": True, "advanced_analytics": True,
    })
    plans.get_or_create(code="community", defaults={
        "name": "Community (simulation)", "additional_listings": 5, "promotion_credits": 100,
        "enhanced_profile": True, "inquiry_tools": True, "advanced_analytics": True, "welfare_only": True,
    })


class Migration(migrations.Migration):
    dependencies = [("monetization", "0001_initial"), ("reputation", "0002_seed_criteria")]

    operations = [
        migrations.RunSQL(
            Path(__file__).with_name("reporting_views.sql").read_text(encoding="utf-8"),
            reverse_sql=";\n".join(f"DROP VIEW {view}" for view in reversed(VIEWS)),
        ),
        migrations.RunPython(seed_plans, reverse_code=migrations.RunPython.noop),
    ]
