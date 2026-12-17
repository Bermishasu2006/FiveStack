
import random
import pandas as pd

from ai_engine.config import DATASET_PATH, DEPARTMENTS, RANDOM_SEED

random.seed(RANDOM_SEED)

# 18 different complaint scenarios for every department.
COMPLAINT_SCENARIOS = {
    "Water Supply": [
        ("Water pipe leakage", "A drinking water pipeline has developed a leak and water is flowing continuously."),
        ("No water supply", "Our residential area has not received municipal water for several days."),
        ("Contaminated water", "Brown coloured water with an unpleasant smell is coming from household taps."),
        ("Low water pressure", "Water reaches upper floor houses with very low pressure."),
        ("Broken public tap", "The public drinking water tap is broken and cannot be closed properly."),
        ("Sewage mixed with water", "Residents suspect sewage contamination in the municipal drinking water line."),
        ("Water tank overflow", "The overhead public water tank is overflowing and wasting stored water."),
        ("Damaged underground pipeline", "Road excavation has damaged an underground water distribution pipe."),
        ("Irregular water timing", "The municipal water supply schedule changes without prior information."),
        ("Water tanker delay", "The scheduled drinking water tanker has not arrived in our locality."),
        ("Dry borewell", "The community borewell has stopped providing water."),
        ("Broken water valve", "A damaged water control valve is causing continuous water leakage."),
        ("Water connection issue", "Several houses are unable to receive water through their new connections."),
        ("Public water shortage", "People in the neighbourhood are struggling to obtain drinking water."),
        ("Leaking water meter", "Water is leaking from the connection near the household meter."),
        ("Water supply interruption", "The pipeline supply is interrupted every day without explanation."),
        ("Damaged storage tank", "The public water storage tank has cracks and is losing water."),
        ("Water quality testing request", "Residents are requesting an inspection and testing of the local drinking water.")
    ],

    "Roads": [
        ("Large pothole", "A deep pothole in the middle of the road is creating a danger for motorists."),
        ("Damaged road surface", "The road surface is broken and needs resurfacing."),
        ("Broken footpath", "The pedestrian footpath has damaged tiles and uneven surfaces."),
        ("Missing road signs", "Traffic direction and warning signs are missing near the junction."),
        ("Road waterlogging", "Rainwater is collecting on the road and preventing vehicles from passing."),
        ("Damaged speed breaker", "A broken speed breaker is difficult for drivers to notice."),
        ("Unfinished road work", "Road construction has remained incomplete and loose materials cover the street."),
        ("Roadside obstruction", "Construction materials are blocking a section of the public road."),
        ("Damaged bridge surface", "The surface of the small public bridge has developed cracks."),
        ("Missing manhole cover", "A road manhole has no cover and creates a hazard for pedestrians."),
        ("Road shoulder erosion", "The edge of the road is eroding and becoming difficult to drive on."),
        ("Poor road drainage", "The road drainage slope is incorrect and rainwater remains on the surface."),
        ("Broken road divider", "A damaged central road divider needs repair."),
        ("Street excavation", "An excavated section of the public road has not been restored."),
        ("Unsafe pedestrian crossing", "The pedestrian crossing markings have faded near the school."),
        ("Damaged bus stop pavement", "The pavement around the public bus stop is broken."),
        ("Road subsidence", "A section of the street has sunk and formed an uneven depression."),
        ("Street paving request", "Residents are requesting proper paving of their unpaved residential street.")
    ],

    "Electricity": [
        ("Power outage", "The entire residential street has had no electricity since morning."),
        ("Exposed live wire", "An exposed electrical cable is hanging within reach of pedestrians."),
        ("Damaged streetlight", "The public streetlight is not illuminating the road after sunset."),
        ("Leaning electric pole", "An electricity distribution pole is leaning towards nearby houses."),
        ("Frequent power cuts", "Electricity supply is interrupted repeatedly throughout the day."),
        ("Transformer overheating", "The local electrical transformer is overheating and producing a burning smell."),
        ("Electrical sparks", "Sparks are coming from a damaged electrical connection near a building."),
        ("Low voltage problem", "Household appliances are not working properly because of low voltage."),
        ("Broken electric insulator", "An insulator on the overhead electricity line appears to be damaged."),
        ("Electric meter fault", "The electricity meter display is blank despite an active connection."),
        ("Burning electrical smell", "A burning smell is coming from the public electrical distribution box."),
        ("Fallen power cable", "An electrical cable has fallen across the roadside."),
        ("Streetlight pole damage", "The streetlight pole is damaged and its electrical fittings are exposed."),
        ("Repeated fuse failure", "The electrical fuse in our street fails repeatedly."),
        ("Electricity billing meter issue", "The electricity meter reading appears incorrect compared with actual usage."),
        ("Damaged junction box", "The public electrical junction box has a broken outer cover."),
        ("Electric supply fluctuation", "Lights and electrical appliances repeatedly flicker because of unstable supply."),
        ("New electricity connection", "Residents have applied for an electricity connection but it has not been provided.")
    ],

    "Sanitation": [
        ("Garbage accumulation", "Uncollected household garbage has accumulated along the roadside."),
        ("Overflowing dustbin", "The public waste bin is full and rubbish is scattered around it."),
        ("Blocked drainage", "Solid waste has blocked the street drainage channel."),
        ("Open sewage drain", "An uncovered sewage drain is creating an unhygienic public environment."),
        ("Public toilet cleaning", "The public toilet is dirty and has not been cleaned regularly."),
        ("Dead animal removal", "A dead animal is lying near the roadside and needs safe removal."),
        ("Illegal waste dumping", "People are dumping bags of household waste on an empty public plot."),
        ("Drainage overflow", "Wastewater from the drainage channel is overflowing onto the street."),
        ("Missed garbage collection", "The municipal garbage collection vehicle has not visited our street this week."),
        ("Plastic waste accumulation", "Plastic bags and disposable materials are collecting near the public park."),
        ("Construction waste dumping", "Construction debris has been dumped on the public footpath."),
        ("Public littering", "The area around the public market is covered with scattered waste."),
        ("Foul smell from garbage", "A strong foul smell is coming from a pile of decomposing waste."),
        ("Waste segregation issue", "Household waste is being mixed because separate collection is unavailable."),
        ("Mosquito breeding in waste", "Stagnant waste containers and discarded items are attracting mosquitoes."),
        ("Sewage manhole blockage", "The sewage manhole is blocked and wastewater is backing up."),
        ("Street sweeping request", "The residential street has not been swept or cleaned for several days."),
        ("Biomedical waste dumping", "Medical waste has been discarded in an ordinary public garbage collection area.")
    ],

    "Health": [
        ("Mosquito breeding", "Mosquitoes are breeding in stagnant water and residents are reporting bites."),
        ("Public health camp", "Residents request a free medical examination camp in the neighbourhood."),
        ("Food safety concern", "Food sold by a nearby vendor appears spoiled and unhygienic."),
        ("Fever cases reported", "Several people in the locality have reported fever and need public health attention."),
        ("Unsafe food handling", "A food establishment is preparing meals without maintaining basic hygiene."),
        ("Animal health concern", "A stray animal appears seriously ill and needs veterinary attention."),
        ("Medical centre shortage", "The government health centre has insufficient essential medical supplies."),
        ("Pest infestation", "Rats are entering houses and creating a public health concern."),
        ("Vaccination camp request", "Parents are requesting a vaccination programme for children in the area."),
        ("Waterborne illness concern", "Residents are reporting stomach problems after consuming local drinking water."),
        ("Unhygienic food stall", "A roadside food stall is operating in an unhygienic environment."),
        ("Public health awareness", "Residents are requesting awareness sessions about seasonal diseases."),
        ("Medical waste exposure", "People may be exposed to discarded medical materials near a public facility."),
        ("Disease prevention request", "Residents are requesting preventive health inspections after reports of infection."),
        ("Lack of ambulance access", "The locality needs better access to emergency medical transport."),
        ("Public clinic maintenance", "The local government clinic requires cleaning and basic maintenance."),
        ("Skin infection concern", "Several residents have reported similar skin irritation and want a health inspection."),
        ("Animal bite treatment access", "Residents need better access to treatment following stray animal bites.")
    ],

    "Police": [
        ("Theft complaint", "A bicycle was stolen from outside a residential building."),
        ("Noise disturbance", "Loud music is being played late at night and disturbing nearby residents."),
        ("Suspicious activity", "Residents have noticed unfamiliar people repeatedly entering a closed property."),
        ("Traffic rule violation", "Drivers are repeatedly ignoring traffic signals near the school."),
        ("Harassment complaint", "A resident has reported repeated harassment by another individual."),
        ("Missing person", "A family has reported a missing relative and is requesting assistance."),
        ("Public disturbance", "A group of people is creating repeated disturbances in a public place."),
        ("Illegal parking complaint", "Vehicles are being parked in a way that blocks the entrance to nearby houses."),
        ("Online fraud complaint", "A resident reports losing money through a suspected online payment scam."),
        ("Lost document report", "A citizen wants to report the loss of an important personal document."),
        ("Neighbour dispute", "A disagreement between neighbours has escalated into repeated verbal arguments."),
        ("Vandalism complaint", "Public property has been deliberately damaged by unknown individuals."),
        ("Threatening behaviour", "A resident reports receiving threatening messages from another person."),
        ("Road accident report", "A citizen is reporting a road accident and requesting police assistance."),
        ("Unauthorised gathering", "A large gathering is blocking a public entrance and causing disturbances."),
        ("Child safety complaint", "A resident is reporting a concern about a child's safety in the neighbourhood."),
        ("Vehicle theft report", "A motorcycle has gone missing from the residential parking area."),
        ("Public safety patrol request", "Residents are requesting police patrols because of repeated security concerns.")
    ]
}

OPENING_PHRASES = [
    "Please look into this issue.",
    "Residents are requesting attention.",
    "Kindly take necessary action.",
    "This problem affects our locality.",
    "We request the concerned department to investigate.",
    "Please arrange an inspection.",
    "People in our area are facing difficulties.",
    "This issue needs to be addressed.",
    "Kindly send the appropriate team.",
    "We request a proper solution.",
    "The issue has continued for several days.",
    "Please take action after verification.",
    "Local residents are concerned about this problem.",
    "We would appreciate an early response.",
    "Please examine the reported situation."
]

LOCATION_PHRASES = [
    "near the bus stop",
    "in our residential street",
    "close to the government school",
    "near the public market",
    "in the main neighbourhood",
    "near the apartment buildings",
    "close to the public park",
    "near the railway crossing",
    "beside the community centre",
    "in our local area",
    "near the main junction",
    "close to the local hospital",
    "beside the public library",
    "near the residential entrance",
    "in the town centre"
]


def generate_dataset():
    records = []

    for department in DEPARTMENTS:
        scenarios = COMPLAINT_SCENARIOS[department]

        for scenario_index, (title, description) in enumerate(scenarios):
            scenario_group = (
                f"{department.lower().replace(' ', '_')}_{scenario_index + 1:02d}"
            )

            for variation in range(15):
                opening = OPENING_PHRASES[variation]
                location = LOCATION_PHRASES[
                    (variation + scenario_index) % len(LOCATION_PHRASES)
                ]

                varied_description = (
                    f"{description} Reported location: {location}. {opening}"
                )

                if variation % 3 == 1:
                    varied_title = f"Problem with {title.lower()}"
                elif variation % 3 == 2:
                    varied_title = f"Request regarding {title.lower()}"
                else:
                    varied_title = title

                records.append({
                    "title": varied_title,
                    "description": varied_description,
                    "department": department,
                    "scenario_group": scenario_group,
                    "source": "synthetic"
                })

    random.shuffle(records)

    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(records)
    df.to_csv(DATASET_PATH, index=False, encoding="utf-8")

    print("CivicPulse AI expanded dataset generated!")
    print(f"Total complaints: {len(df)}")
    print(f"Unique scenario groups: {df['scenario_group'].nunique()}")
    print("\nDepartment distribution:")
    print(df["department"].value_counts())
    print(f"\nSaved to: {DATASET_PATH}")


if __name__ == "__main__":
    generate_dataset()
