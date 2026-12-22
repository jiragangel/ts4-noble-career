import random

from career_service import getCareerInstance
from utils import check_bit_on_sim, get_children_of_sim, get_full_name
import services # type: ignore
from sims4.resources import Types # type: ignore
from tuning_ids import Constants
from sims.sim_info_types import Species # type: ignore

def populate_unmarried_club(output_func):
    club_service = services.get_club_service()
    sim_manager = services.sim_info_manager()
    if club_service is None:
        output_func("Club service not found.")
        return

    clubs_by_name = {
        club._name.casefold(): club
        for club in club_service.clubs
        if isinstance(club._name, str)
    }
    unmarried_club = clubs_by_name.get("unmarried")
    if unmarried_club is None:
        output_func('Could not find a club named "unmarried".')
    elif sim_manager is None:
        output_func('Could not populate "unmarried": Sim info manager not found.')
    else:
        active_sim_info = services.active_sim_info()
        removed_count = 0
        for member in list(unmarried_club.members):
            if member is None or (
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
                or not (sim_info.is_young_adult or sim_info.is_adult)
                or sim_info.spouse_sim_id
                or get_children_of_sim(sim_info)
                or sim_info.sim_id in member_ids
            ):
                continue
            unmarried_club.add_member(sim_info)
            member_ids.add(sim_info.sim_id)
            added_count += 1

        output_func(
            f'Updated "unmarried": removed {removed_count} married or parent '
            f'members and added {added_count} eligible Sims.'
        )

    noble_club = clubs_by_name.get("no adults allowed")
    if noble_club is None:
        output_func('Could not find a club named "no adults allowed".')
        return

    noble_removed_count = 0
    for member in list(noble_club.members):
        if member is not None and getCareerInstance(member) is not None:
            noble_club.remove_member(member)
            noble_removed_count += 1

    output_func(
        f'Removed {noble_removed_count} Sims with a Noble career from '
        f'"no adults allowed".'
    )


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
