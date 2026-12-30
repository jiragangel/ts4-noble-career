import services # type: ignore
from sims4.resources import Types # type: ignore
from tuning_ids import Constants
import random
from sims.sim_info_types import Species # type: ignore
from utils import get_full_name, write_to_log # type: ignore

def add_random_career(output_func):
    instance_manager = services.get_instance_manager(Types.CAREER)

    for sim_info in services.sim_info_manager().get_all():
        if (sim_info.is_young_adult or sim_info.is_adult) and sim_info.species == Species.HUMAN:
            tracker = sim_info.career_tracker
            if tracker is None:
                return None
            
            output_func(f"{sim_info.first_name} {sim_info.last_name} has {len(tracker.careers.values())} career")

            if (len(tracker.careers.values()) == 0):
                # Instantiate and add career
                random_career_id = random.choice([Constants.BUSINESS, Constants.CULINARY, Constants.ENTERTAINER, Constants.DOCTOR])
                career_tuning = instance_manager.get(random_career_id)
                new_career_instance = career_tuning(sim_info)
                sim_info.career_tracker.add_career(new_career_instance)

                career_instance = getCareerInstance(sim_info, random_career_id)
                promotion_count = random.randint(1, 9)
                career_instance.promote(promotion_count)
                output_func(f"Added career to {sim_info.first_name} {sim_info.last_name} and promoted {promotion_count} times.")

def add_noble_career_to_sim(output_func, sim_info, target_career_level = None):
    noble_career_id = Constants.NOBLE
    instance_manager = services.get_instance_manager(Types.CAREER)
    noble_career_tuning = instance_manager.get(noble_career_id)
    randomized_career_level = 1
    if target_career_level is None:
        randomized_career_level = random.randint(0, 8)
    else:
        randomized_career_level = target_career_level

    tracker = sim_info.career_tracker
    if tracker is None:
        output_func(f"Could not add Noble career to {get_full_name(sim_info)}: career tracker not found.")
        return

    career_instance = getCareerInstance(sim_info, noble_career_id)
    if career_instance is None:
        new_career_instance = noble_career_tuning(sim_info)
        tracker.add_career(new_career_instance)
    
    kingdom_manager = services.kingdom_service()
    kingdom_manager.add_noble_career(sim_info.id)

    career_instance = getCareerInstance(sim_info, noble_career_id)
    if career_instance is None:
        output_func(f"Could not find Noble career for {get_full_name(sim_info)} after adding it.")
        return

    if randomized_career_level > career_instance.level:
        career_instance.promote(randomized_career_level - career_instance.level)
    output_func(f"Added Noble career ({randomized_career_level}) to {sim_info.first_name} {sim_info.last_name}")

def randomize_nobles(name, output_func):
    output_func(f"randomize_nobles name='{name}'")
    if not name == '':
        for sim_info in services.sim_info_manager().get_all():
            output_func(f"{name} {get_full_name(sim_info)}")
            if name.lower() == get_full_name(sim_info).lower():
                add_noble_career_to_sim(output_func, sim_info)
                break
    else:
        for sim_info in services.sim_info_manager().get_all():
            if sim_info.is_teen and random.randint(1, 4) == 1 and sim_info.species == Species.HUMAN:
                add_noble_career_to_sim(output_func, sim_info)


def fix_nobles(output_func):
    fixed_count = 0

    for sim_info in services.sim_info_manager().get_all():
        career_instance = getCareerInstance(sim_info)
        if career_instance is None:
            continue

        if career_instance.level > 1:
            career_instance.demote(1)
        career_instance.promote(1)
        fixed_count += 1
        output_func(f"Fixed Noble career for {get_full_name(sim_info)}")

    output_func(f"Fixed Noble careers for {fixed_count} Sims.")


def getCareerInstance(sim_info, career_id = Constants.NOBLE):
    career_manager = services.get_instance_manager(Types.CAREER)
    career_target = career_manager.get(career_id) 
    if not sim_info.is_teen_or_older:
        return None

    tracker = sim_info.career_tracker
    if tracker is None:
        return None

    for career_instance in tracker.careers.values():
        if isinstance(career_instance, career_target):
            return career_instance
    
    return None

def isValidForCareer(sim_info):
    if not sim_info.is_teen_or_older:
        return False

    tracker = sim_info.career_tracker
    if tracker is None:
        return True

    if len(tracker.careers.values()) > 0:
        return False
    
    return True

def iterate_sims_on_active_lot(output):
    try:
        # 1. Get the active lot object
        active_lot = services.active_lot()
        if active_lot is None:
            return

        active_household_id = services.active_household_id()

        # 2. Get the Sim Info Manager
        sim_info_manager = services.sim_info_manager()
        if sim_info_manager is None:
            return

        # 3. instanced_sims_gen() yields Sim instances directly
        for sim_instance in sim_info_manager.instanced_sims_gen():
            if sim_instance is not None:
                
                # 4. Check if the Sim's physical position is within the active lot boundaries
                if active_lot.is_position_on_lot(sim_instance.position):
                    
                    # Safe to grab sim_info from the instance now
                    sim_info = sim_instance.sim_info
                    household = getattr(sim_info, 'household', None)
                    sim_household_id = getattr(sim_info, 'household_id', None)
                    if sim_household_id is None and household is not None:
                        sim_household_id = getattr(household, 'id', None)
                        if sim_household_id is None:
                            sim_household_id = getattr(household, 'household_id', None)

                    if active_household_id is not None and sim_household_id == active_household_id:
                        continue

                    add_noble_career_to_sim(output, sim_info)
                    
    except Exception as e:
        output(f"ERR Sim {get_full_name(sim_info)}: {str(e)}")