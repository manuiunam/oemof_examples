# Result Handling with emissions
# for investment

import pandas as pd

def get_relative_investment(results, scenario_name:str=""):
    components_invested = results["invest"]
    components_invested = components_invested.rename(index={0: "cap_new"})
    print(components_invested)

    co2_results = {}
    epc_results = {}

    for (source, target), value in components_invested.items():
        flow = source.outputs[target]

        co2_factor = 0
        if "emission_factor" in flow.investment.custom_properties:
            co2_factor = flow.investment.custom_properties["emission_factor"]
        co2_results[source,target] = float(value.iloc[0] * co2_factor)

        epc = 0
        epc = flow.investment.ep_costs
        epc_results[source,target] = float(value.iloc[0] * epc)

    relative_invest = components_invested.T.copy()
    relative_invest.columns = ["cap_new"]

    relative_invest["epc"] = pd.Series(epc_results)
    relative_invest["emissions"] = pd.Series(co2_results)

    print(relative_invest)
    return relative_invest


def calculate_absolute_investment(relative_invest, year_fraction=1, periods=20):
    relative_invest = relative_invest.copy()
    for source, target in relative_invest.index:
        # if isinstance(source, str): continue
        flow = source.outputs[target]
        yearly_corrector = float(1 / year_fraction)
        # todo check math
        total_corrector = flow.investment.lifetime if  flow.investment.lifetime <= periods else flow.investment.lifetime + flow.investment.lifetime/periods
        relative_invest.loc[relative_invest.index == (source, target), relative_invest.columns != "cap_new"] *= yearly_corrector
        relative_invest.loc[(source,target),"total_costs"] = relative_invest.loc[(source,target),"epc"] * total_corrector
        relative_invest.loc[(source,target),"total_emissions"] = relative_invest.loc[(source,target),"emissions"] * total_corrector


    print(relative_invest)
    return relative_invest


"""----------------------------------FLOW SECTION---------------------------------------------------------"""


def get_relative_flows(results, filter_nodes:list=[], filter_flows:list=[]):
    flows = results["flow"]
    totals = {}

    for source, target in flows:
        if filter_nodes and source not in filter_nodes:
            continue

        flow_obj = source.outputs[target]
        if filter_flows and flow_obj not in filter_flows:
            continue

        totals[flow_obj] = {
            "total": float(results["flow"][(source, target)].sum()),
            "min": float(results["flow"][(source, target)].min()),
            "max": float(results["flow"][(source, target)].max())
        }

    #print(totals)
    return totals


def add_kpis_to_flows_T(totals):
    index = pd.MultiIndex.from_tuples(
        [(flow.input, flow.output) for flow in totals],
        #names=['input', 'output']
    )
    flows_kpis = pd.DataFrame(
        index=index,
        columns=['flow', 'total', 'costs', 'emissions']
    )

    for flow in totals:
        idx = (flow.input, flow.output)

        flows_kpis.loc[idx, 'flow'] = flow
        flows_kpis.loc[idx, 'total'] = totals[flow]['total']
        flows_kpis.loc[idx, 'min'] = totals[flow]['min']
        flows_kpis.loc[idx, 'max'] = totals[flow]['max']
        flows_kpis.loc[idx, 'costs'] = 0 if flow.variable_costs == 0 else float(flow.variable_costs) * totals[flow]['total']
        flows_kpis.loc[idx, 'emissions'] = float(flow.custom_properties['emission_factor']) * totals[flow]['total'] if 'emission_factor' in flow.custom_properties else 0

    print(flows_kpis)
    return flows_kpis


def calculate_absolute_flows(flows, year_fraction=1):
    absolute_flows = flows.copy()
    for source, target in absolute_flows.index:
        flow = absolute_flows.loc[(source, target),'flow']
        corrector = 1 / year_fraction
        absolute_flows.loc[absolute_flows.index == (source, target), ['total','costs','emissions']] *= corrector

    print(absolute_flows)
    return absolute_flows


def concat_to_annuity_kpis(investment, flows):
    # todo concat columns correctly
    df_combined = pd.concat([investment, flows], axis=1)
    annuity_costs = df_combined["epc"].dropna().sum() + df_combined["costs"].dropna().sum()
    #annuity_emissions = df_combined["emissions"].dropna().sum()
    annuity_emissions = investment["emissions"].dropna().sum() + flows["emissions"].dropna().sum()
    return annuity_costs, annuity_emissions


def polish_results(results, year_fraction=1, periods=20):
    relative_invest = get_relative_investment(results)
    absolute_invest = calculate_absolute_investment(relative_invest, year_fraction, periods)

    totals_flows = get_relative_flows(results)
    relative_flows = get_relative_flows(results)
    kpi_flows = add_kpis_to_flows_T(relative_flows)
    absolute_flows = calculate_absolute_flows(kpi_flows, year_fraction)

    annuity, emissions = concat_to_annuity_kpis(absolute_invest, absolute_flows)
    print("Annuity costs: ", annuity)
    print("Annuity emissions: ", emissions)
    return annuity, emissions