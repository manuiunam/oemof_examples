# Setup of the ES

import matplotlib.pyplot as plt
import pandas as pd

from oemof import solph
from oemof.solph import constraints, Investment
from pyomo.core.base import component

time_index = solph.create_time_index(
    year=2026,
    interval=1,     # 0.25 for 15 min
    number=24,      # None --> 8761 h/a / interval
)
time_steps = time_index[-1] - time_index[0]
year_fraction = ((time_steps) / pd.Timedelta(days=366 if time_index[0].is_leap_year else 365))
hardware_lifetime = 20 # a

energysystem = solph.EnergySystem(timeindex=time_index)

# factors kg/kWh from BISKO
co2_ele = 0.420
co2_gas = 0.242 # natgas
# co2_gas = 0.152
# factors kg/kW
co2_hw_pv = 550
co2_hw_heater = 213 / 20 / 1000    # g CO2 / kW / g/kg
co2_hw_hp = 465 / 10 / 1000        # g CO2 / kW / g/kg

# Bus
## Gas
bus_gas = solph.Bus(label="Gas")
## Electro
bus_ele = solph.Bus(label="Electricity")
## Heat
bus_heat = solph.Bus(label="Heat")

energysystem.add(
    bus_gas,
    bus_ele,
    bus_heat,
)

# Sources
## PV
pv_profile = [ # -
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.08403, 0.24741, 0.308595, 0.39654,
    0.414285, 0.36735, 0.273915, 0.156585, 0.00423, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0
]
pv_cap_max = 8 # kW
#"""
pv = solph.components.Source(
    label="PV",
    outputs={bus_ele: solph.Flow(
        nominal_capacity=Investment(
            maximum=pv_cap_max,
            ep_costs=2000/hardware_lifetime * year_fraction,       # 1000 € / 20a * o.o/365d
            custom_properties={
                "emission_factor": co2_hw_pv /hardware_lifetime * year_fraction,
            },
            lifetime=hardware_lifetime,
        ),
        maximum=pv_profile,

    )}
)
#"""

## grid electricity
grid_ele = solph.components.Source(
    label="grid_ele",
    outputs={bus_ele: solph.Flow(
        variable_costs=0.40,    # €/kWh
        custom_properties={
            "emission_factor": co2_ele
        },   # kg/kWh
    )}
)

## grid gas
grid_natgas = solph.components.Source(
    label="grid_natgas",
    outputs={bus_gas: solph.Flow(
        variable_costs=0.16,    # €/kWh
        custom_properties={
            "emission_factor": co2_gas,
        },   # kg/kWh
    )}
)

energysystem.add(
    pv,
    grid_ele,
    grid_natgas
)
#

# DEMAND
##  excess
excess = solph.components.Sink(
    label="excess",
    inputs={
        bus_ele: solph.Flow()
    }
)

## demand electricity house
electricity_demand_profile = [ 0.3, 0.25, 0.2, 0.2, 0.25, 0.4, 0.6, 0.7, 0.5, 0.4, 0.35, 0.35, 0.4, 0.4, 0.4, 0.45, 0.6, 0.8, 1.0, 0.9, 0.8, 0.7, 0.5, 0.4 ]
demand_capacity = 4

electricity_demand = solph.components.Sink(
    label="electricity_demand",
    inputs={
        bus_ele: solph.Flow(
            nominal_capacity=demand_capacity,
            fix=electricity_demand_profile
        )
    }
)

## demand heat house
heat_demand_profile = [0.2, 0.3, 0.4, 0.4, 0.45, 0.35, 0.3, 0.25, 0.2, 0.1, 0.05, 0.1, 0.05, 0.05, 0.1, 0.05, 0.1, 0.15, 0.15, 0.1, 0.15, 0.20, 0.2, 0.2, 0.2]
heat_demand_capacity = 8
heat_demand = solph.components.Sink(
    label="heat_demand",
    inputs={
        bus_heat: solph.Flow(
            nominal_capacity=heat_demand_capacity,
            fix=heat_demand_profile
        )
    }
)

energysystem.add(
    excess,
    electricity_demand,
    heat_demand
)
#

# CONVERT

## Gas Heizkessel
heater_cap = heat_demand_capacity * 1.3
heater_efficiency = 0.95

invest_heater_cap = Investment(
            maximum=heat_demand_capacity * 1.3,   # kW
            ep_costs=800 / hardware_lifetime * year_fraction,
            custom_properties={"emission_factor": co2_hw_heater / hardware_lifetime * year_fraction},
            lifetime=hardware_lifetime,
    )

if False:
    heater_cap = invest_heater_cap
heater_gas = solph.components.Converter(
    label="heater_gas",
    inputs={bus_gas: solph.Flow()},
    outputs={bus_heat: solph.Flow(
        nominal_capacity=heater_cap
        )},
    conversion_factors={bus_heat: heater_efficiency},
)

## heat pump
### todo find a good solution to implement electrical and total power relation to invest
hp_cap = heat_demand_capacity * 1.3
cop_fix = 3.2

invest_hp_cap = Investment(
            maximum=heat_demand_capacity * 1.3,   # kW
            ep_costs=3000 / hardware_lifetime * year_fraction * cop_fix,
            custom_properties={"emission_factor": co2_hw_hp / hardware_lifetime * year_fraction}, #  * cop_fix
            lifetime=hardware_lifetime,
    )

if True:
    hp_cap = invest_hp_cap
heat_pump = solph.components.Converter(
    label="heat_pump",
    inputs={bus_ele: solph.Flow()},
    outputs={bus_heat: solph.Flow(
        nominal_capacity=hp_cap
    )},
    conversion_factors={bus_heat: cop_fix},
)

energysystem.add(
    heater_gas,
    heat_pump,
)

