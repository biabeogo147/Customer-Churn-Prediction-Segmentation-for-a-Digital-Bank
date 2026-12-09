# Original Kaggle customer profiles

10,000 customer records and 2,037 positive, undated churn labels (20.37%).

![Age and positive balance distributions](profile_distributions.png)

3,617 legitimate zero balances. Positive balance bins use distinct empirical quartile cuts, with equal-to-cut amounts in the lower group. Valid tail values are retained.

- Age: 359 outside the 1.5 IQR fences.
- Positive balance: 73 outside the 1.5 IQR fences.

| Dimension | Group | Customers | Churn cases | Churn rate |
|---|---|---:|---:|---:|
| age | 18–29 | 1,641 | 124 | 7.56% |
| age | 30–39 | 4,346 | 473 | 10.88% |
| age | 40–49 | 2,618 | 806 | 30.79% |
| age | 50–59 | 869 | 487 | 56.04% |
| age | 60+ | 526 | 147 | 27.95% |
| products | 1 | 5,084 | 1,409 | 27.71% |
| products | 2 | 4,590 | 348 | 7.58% |
| products | 3 | 266 | 220 | 82.71% |
| products | 4 | 60 | 60 | 100.00% |
| balance | Zero balance | 3,617 | 500 | 13.82% |
| balance | Positive 1 (0.0000, 100,181.9750] EUR | 1,596 | 329 | 20.61% |
| balance | Positive 2 (100,181.9750, 119,839.6900] EUR | 1,596 | 437 | 27.38% |
| balance | Positive 3 (119,839.6900, 139,512.2900] EUR | 1,595 | 404 | 25.33% |
| balance | Positive 4 (139,512.2900, ∞) EUR | 1,596 | 367 | 22.99% |

![Spearman rank correlations](profile_correlations.png)

Largest absolute rank correlations with churn among these fields: Age (+0.324), Active (-0.156). These are descriptive associations for this sample. The product-by-activity table supports comparison with the activity mix and shows small groups.
