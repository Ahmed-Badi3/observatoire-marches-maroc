# Step 1.0: a list of dictionaries, a function and a loop.
# All companies and figures are fictitious, in millions of MAD.

companies = [
    {"name": "Bank A", "net_income": 1500, "equity": 12000},
    {"name": "Telecom B", "net_income": 2400, "equity": 9600},
    {"name": "Retail C", "net_income": 300, "equity": 2500},
]


def roe(net_income, equity):
    """Return the return on equity as a percentage."""
    return net_income / equity * 100


for company in companies:
    result = roe(company["net_income"], company["equity"])
    print(f"{company['name']}: ROE = {result:.1f} %")
