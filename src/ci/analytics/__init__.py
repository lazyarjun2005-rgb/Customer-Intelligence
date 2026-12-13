"""Analytics layer: RFM, cohorts, revenue, products, customers, temporal churn.

Modules
-------
rfm        customer_rfm            (RFM scores + segment labels)
revenue    monthly_revenue        (gross / returned / cancelled / net + growth)
cohorts    cohort_retention       (acquisition cohorts x month offset)
products   product_analytics, category_analytics
customers  customer_analytics, customer_acquisition_monthly,
           geographic_analytics, traffic_source_analytics
temporal   churn_training_features, churn_cutoffs, churn_dataset_metadata
build      build_all() orchestrator
"""