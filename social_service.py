import random

from career_service import getCareerInstance
from utils import (
    check_bit_on_sim,
    get_children_of_sim,
    get_full_name,
    is_noble_or_child_of_noble,
    log_notification,
)
import services # type: ignore
from sims4.resources import Types # type: ignore
from tuning_ids import Constants
from sims.sim_info_types import Species # type: ignore

def get_clubs_by_name(name, output_func):
    club_service = services.get_club_service()
    if club_service is None:
        output_func("Club service not found.")
        return None
    clubs_by_name = {
        club._name.casefold(): club
        for club in club_service.clubs
        if isinstance(club._name, str)
    }
    return clubs_by_name.get(name)

def populate_unmarried_club(output_func):
    unmarried_club = get_clubs_by_name("unmarried", output_func)
    if unmarried_club is None:
        output_func('Could not find a club named "unmarried".')
        return

    sim_manager = services.sim_info_manager()
    if sim_manager is None:
        output_func('Could not populate "unmarried": Sim info manager not found.')
        return

    active_sim_info = services.active_sim_info()
    removed_count = 0
    for member in list(unmarried_club.members):
        if member is None:
            continue
        if is_noble_or_child_of_noble(member):
            unmarried_club.remove_member(member)
            removed_count += 1
            continue
        if (
            active_sim_info is not None
            and member.sim_id == active_sim_info.sim_id
        ):
            continue
        if member.spouse_sim_id or get_children_of_sim(member):
            unmarried_club.remove_member(member)
            removed_count += 1

    member_ids = {
        member.sim_id
        for member in unmarried_club.members
        if member is not None
    }
    added_count = 0
    for sim_info in sim_manager.get_all():
        if (
            sim_info is None
            or sim_info.species != Species.HUMAN
            or not (
                sim_info.is_teen
                or sim_info.is_young_adult
                or sim_info.is_adult
            )
            or is_noble_or_child_of_noble(sim_info)
            or sim_info.spouse_sim_id
            or get_children_of_sim(sim_info)
            or sim_info.sim_id in member_ids
        ):
            continue
        unmarried_club.add_member(sim_info)
        member_ids.add(sim_info.sim_id)
        added_count += 1

    output_func(
        f'Updated "unmarried": removed {removed_count} sims'
        f', and added {added_count} eligible Sims.'
    )

def populate_teen_club(output_func):
    noble_club = get_clubs_by_name("no adults allowed", output_func)
    if noble_club is None:
        output_func('Could not find a club named "no adults allowed".')
        return

    removed_count = 0
    for member in list(noble_club.members):
        if member is not None and is_noble_or_child_of_noble(member):
            noble_club.remove_member(member)
            removed_count += 1

    member_ids = {
        member.sim_id
        for member in noble_club.members
        if member is not None
    }

    sim_manager = services.sim_info_manager()
    added_count = 0;
    
    for sim_info in sim_manager.get_all():
        if (
            sim_info is None
            or sim_info.species != Species.HUMAN
            or not sim_info.is_teen
            or is_noble_or_child_of_noble(sim_info)
            or sim_info.sim_id in member_ids
        ):
            continue
        noble_club.add_member(sim_info)
        member_ids.add(sim_info.sim_id)
        added_count += 1

    output_func(
        f'Removed {removed_count} Sims with a Noble career from '
        f'"no adults allowed" and added {added_count} eligible Sims.'
    )

def populate_kings_and_queens_club(output_func):
    club = get_clubs_by_name("kings and queens", output_func)
    if club is None:
        output_func('Could not find a club named "kings and queens".')
        return

    removed_count = 0
    for member in list(club.members):
        career = getCareerInstance(member)
        log_notification(member, f"Checking {get_full_name(member)} for Kings and Queens club membership. {career.level if career else None}")
        if career is None or career.level < 9:
            club.remove_member(member)
            removed_count += 1

    member_ids = {
        member.sim_id
        for member in club.members
        if member is not None
    }

    sim_manager = services.sim_info_manager()
    added_count = 0;
    
    for sim_info in sim_manager.get_all():
        career = getCareerInstance(sim_info)
        if (
            sim_info is None or career is None
            or career.level < 9
        ):
            continue
        club.add_member(sim_info)
        member_ids.add(sim_info.sim_id)
        added_count += 1

    output_func(
        f'Removed {removed_count} sims from "kings and queens" and added {added_count} eligible Sims.'
    )

def populate_aristocrats_club(output_func):
    club = get_clubs_by_name("the aristocrats", output_func)
    if club is None:
        output_func('Could not find a club named "the aristocrats".')
        return

    removed_count = 0
    for member in list(club.members):
        career = getCareerInstance(member)
        if career is None or career.level == 9:
            club.remove_member(member)
            removed_count += 1

    member_ids = {
        member.sim_id
        for member in club.members
        if member is not None
    }

    sim_manager = services.sim_info_manager()
    added_count = 0;
    
    for sim_info in sim_manager.get_all():
        career = getCareerInstance(sim_info)
        if (
            sim_info is None or career is None
            or career.level == 9
        ):
            continue
        club.add_member(sim_info)
        member_ids.add(sim_info.sim_id)
        added_count += 1

    output_func(
        f'Removed {removed_count} sims from "the aristocrats" and added {added_count} eligible Sims.'
    )

def populate_clubs(output_func):
    populate_unmarried_club(output_func)
    populate_teen_club(output_func)
    populate_kings_and_queens_club(output_func)
    populate_aristocrats_club(output_func)

def get_partner(target_sim, output_func):
    sim_manager = services.sim_info_manager()
    bit_manager = services.get_instance_manager(Types.RELATIONSHIP_BIT)
    match_sim = None
    sims = list(sim_manager.get_all())
    random.shuffle(sims)
    for sim in sims:
        if sim.sim_id != target_sim.sim_id and sim.age == target_sim.age and sim.gender != target_sim.gender and not check_bit_on_sim(sim, target_sim, bit_manager.get(Constants.BROKEN_UP)):
            # Check for existing partner bit (15825)
            if not any((bit.guid64 == Constants.PARTNER or bit.guid64 == Constants.SECRET_LOVER) for bit in sim.relationship_tracker.get_all_bits()) and get_full_name(sim) != 'Grim Reaper':
                match_sim = sim
                break
            else:
                output_func(f"Not a match {get_full_name(sim)} for {get_full_name(target_sim)}")

    if match_sim:
        stat_manager = services.get_instance_manager(Types.STATISTIC)

        relationship_bit = bit_manager.get(Constants.PARTNER);
        if any((bit.guid64 == Constants.PARTNER or bit.guid64 == Constants.MARRIED) for bit in target_sim.relationship_tracker.get_all_bits()):
            relationship_bit = bit_manager.get(Constants.SECRET_LOVER);
        
        # Add Bits and Scores
        target_sim.relationship_tracker.add_relationship_bit(match_sim.sim_id, relationship_bit) # Married
        target_sim.relationship_tracker.add_relationship_bit(match_sim.sim_id, bit_manager.get(Constants.HAS_MET)) # Has Met
        target_sim.relationship_tracker.set_relationship_score(match_sim.sim_id, 100, stat_manager.get(Constants.FRIENDSHIP)) # Friendship
        target_sim.relationship_tracker.set_relationship_score(match_sim.sim_id, 100, stat_manager.get(Constants.ROMANCE)) # Romance
        output_func(f"Matched {get_full_name(target_sim)} with {get_full_name(match_sim)}")
    else:
        output_func(f"No match found for {get_full_name(target_sim)}")

def find_and_marry_partner(first_name: str, last_name: str, output_func):
    try:
        sim_manager = services.sim_info_manager()
        target_sim = next((s for s in sim_manager.get_all() if s.first_name.lower() == first_name.lower() and s.last_name.lower() == last_name.lower()), None)
        
        if not target_sim:
            output_func("Target Sim not found. Will iterate all teens")
            for sim_info in services.sim_info_manager().get_all():
                if sim_info.is_teen and sim_info.species == Species.HUMAN and not any((bit.guid64 == Constants.PARTNER) for bit in sim_info.relationship_tracker.get_all_bits()):
                    get_partner(sim_info, output_func)
        else:
            get_partner(target_sim, output_func)

        
    except Exception as e:
        output_func(f"Error {e}")


def marry_and_move_sim(first_full_name: str, second_full_name: str, output_func):
    first_full_name = first_full_name.strip()
    second_full_name = second_full_name.strip()
    if not first_full_name or not second_full_name:
        output_func("Provide the full names of both Sims.")
        return False

    sim_manager = services.sim_info_manager()
    household_manager = services.household_manager()
    if sim_manager is None or household_manager is None:
        output_func("Sim info or household manager not found.")
        return False

    def find_sim(full_name):
        matches = [
            sim_info
            for sim_info in sim_manager.get_all()
            if sim_info is not None
            and get_full_name(sim_info).strip().casefold() == full_name.casefold()
        ]
        if len(matches) > 1:
            output_func(f'Multiple Sims found named "{full_name}".')
            return None
        if not matches:
            output_func(f'Sim "{full_name}" not found.')
            return None
        return matches[0]

    first_sim = find_sim(first_full_name)
    if first_sim is None:
        return False
    second_sim = find_sim(second_full_name)
    if second_sim is None:
        return False
    if first_sim.sim_id == second_sim.sim_id:
        output_func("Choose two different Sims.")
        return False

    target_household = first_sim.household
    source_household = second_sim.household
    if target_household is None or source_household is None:
        output_func("Both Sims must belong to a household.")
        return False

    if (
        first_sim.spouse_sim_id
        and first_sim.spouse_sim_id != second_sim.sim_id
    ) or (
        second_sim.spouse_sim_id
        and second_sim.spouse_sim_id != first_sim.sim_id
    ):
        output_func("One or both Sims are already married to someone else.")
        return False

    already_married = (
        first_sim.spouse_sim_id == second_sim.sim_id
        or second_sim.spouse_sim_id == first_sim.sim_id
    )
    married_bit = None
    has_met_bit = None
    friendship_stat = None
    romance_stat = None
    if not already_married:
        relationship_bit_manager = services.get_instance_manager(
            Types.RELATIONSHIP_BIT
        )
        statistic_manager = services.get_instance_manager(Types.STATISTIC)
        if relationship_bit_manager is None or statistic_manager is None:
            output_func("Could not load relationship managers for marriage.")
            return False

        married_bit = relationship_bit_manager.get(Constants.MARRIED)
        has_met_bit = relationship_bit_manager.get(Constants.HAS_MET)
        friendship_stat = statistic_manager.get(Constants.FRIENDSHIP)
        romance_stat = statistic_manager.get(Constants.ROMANCE)
        if (
            married_bit is None
            or has_met_bit is None
            or friendship_stat is None
            or romance_stat is None
        ):
            output_func("Could not load relationship tuning for marriage.")
            return False

    source_zone_id = source_household.home_zone_id
    source_lot_cleared = False
    second_sim_moved = source_household is target_household
    marriage_started = False
    original_last_name = second_sim.last_name
    try:
        if not already_married:
            marriage_started = True
            first_sim.relationship_tracker.add_relationship_bit(
                second_sim.sim_id, married_bit
            )
            first_sim.relationship_tracker.add_relationship_bit(
                second_sim.sim_id, has_met_bit
            )
            first_sim.relationship_tracker.set_relationship_score(
                second_sim.sim_id, 100, friendship_stat
            )
            first_sim.relationship_tracker.set_relationship_score(
                second_sim.sim_id, 100, romance_stat
            )
            second_sim.last_name = first_sim.last_name

        if source_household is not target_household:
            if source_household.household_size == 1:
                source_household.clear_household_lot_ownership()
                source_lot_cleared = True
            moved = household_manager.switch_sim_from_household_to_target_household(
                second_sim, source_household, target_household
            )
            if not moved:
                raise RuntimeError("The second Sim could not be transferred.")
            second_sim_moved = True

        if already_married:
            status = "are already married"
        else:
            status = "married"
        if source_household is target_household:
            output_func(
                f"{get_full_name(first_sim)} and {get_full_name(second_sim)} "
                f"{status} and already share a household."
            )
        else:
            output_func(
                f"{get_full_name(first_sim)} and {get_full_name(second_sim)} "
                f"{status}; moved {get_full_name(second_sim)} into "
                f"{target_household.name}'s household."
            )
        return True
    except Exception as error:
        if second_sim_moved and source_household is not target_household:
            try:
                moved_back = household_manager.switch_sim_from_household_to_target_household(
                    second_sim, target_household, source_household
                )
                if not moved_back:
                    raise RuntimeError(
                        "The second Sim could not be returned to their household."
                    )
            except Exception as rollback_error:
                output_func(f"Error rolling back household transfer: {rollback_error}")
        if marriage_started:
            try:
                first_sim.relationship_tracker.remove_relationship_bit(
                    second_sim.sim_id, married_bit
                )
                second_sim.last_name = original_last_name
            except Exception as rollback_error:
                output_func(f"Error rolling back marriage: {rollback_error}")
        if source_lot_cleared and source_household.home_zone_id == 0:
            source_household.set_household_lot_ownership(zone_id=source_zone_id)
        output_func(
            f"Error marrying and moving {get_full_name(second_sim)}: {error}"
        )
        return False
