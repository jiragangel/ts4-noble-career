import sims4.log  # type: ignore
import random
import services  # type: ignore
from sims.sim_info import SimInfo  # type: ignore
from sims4.resources import Types  # type: ignore
from sims.sim_info_types import Gender, Species  # type: ignore

import household_service
from tuning_ids import Constants
from utils import get_full_name, is_noble_or_child_of_noble, log_notification

logger = sims4.log.Logger("NobleCareerAgeUp")


def _find_noble_spouse(aged_up_sim):
    sim_manager = services.sim_info_manager()
    if sim_manager is None:
        return None

    candidates = [
        sim_info
        for sim_info in sim_manager.get_all()
        if sim_info is not None
        and sim_info.sim_id != aged_up_sim.sim_id
        and sim_info.species == Species.HUMAN
        and sim_info.age == aged_up_sim.age
        and sim_info.gender != aged_up_sim.gender
        and not sim_info.spouse_sim_id
        and not is_noble_or_child_of_noble(sim_info)
    ]
    if not candidates:
        return None

    return random.choice(candidates)


def _make_female_pregnant(first_sim, second_sim):
    female = first_sim if first_sim.gender == Gender.FEMALE else second_sim
    male = second_sim if female is first_sim else first_sim
    if female.gender != Gender.FEMALE or male.gender != Gender.MALE:
        return

    pregnancy_tracker = getattr(female, "pregnancy_tracker", None)
    if pregnancy_tracker is None:
        log_notification(
            first_sim,
            f"Could not make {female.first_name} {female.last_name} pregnant: "
            "pregnancy tracker not found.",
            female,
        )
        return

    try:
        is_pregnant = getattr(pregnancy_tracker, "is_pregnant", False)
        if callable(is_pregnant):
            is_pregnant = is_pregnant()
        if is_pregnant:
            return

        pregnancy_tracker.start_pregnancy(female, male)
        log_notification(
            first_sim,
            f"{female.first_name} {female.last_name} became pregnant after marriage.",
            female,
        )
    except Exception as pregnancy_error:
        log_notification(
            first_sim,
            f"Could not make {female.first_name} {female.last_name} pregnant: "
            f"{pregnancy_error}",
            female,
        )


def _marry_sims(first_sim, second_sim):
    relationship_bit_manager = services.get_instance_manager(Types.RELATIONSHIP_BIT)
    statistic_manager = services.get_instance_manager(Types.STATISTIC)
    new_surname = household_service.get_surname()
    if relationship_bit_manager is None or statistic_manager is None:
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
        return False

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
    first_sim.last_name = new_surname
    second_sim.last_name = new_surname
    log_notification(
        first_sim,
        f"{get_full_name(first_sim)} and {get_full_name(second_sim)} are now married.",
        second_sim
    )
    _make_female_pregnant(first_sim, second_sim)
    return True


def _get_random_available_residential_lot():
    household_manager = services.household_manager()
    persistence_service = services.get_persistence_service()
    venue_service = services.venue_service()
    if household_manager is None or persistence_service is None or venue_service is None:
        return None

    occupied_zone_ids = {
        household.home_zone_id
        for household in household_manager.get_all()
        if household is not None and household.home_zone_id
    }
    available_lots = []
    for lot in persistence_service.get_lots_proto_buff_gen():
        zone_id = lot.zone_instance_id
        if not zone_id or zone_id in occupied_zone_ids:
            continue
        venue = venue_service.get_venue_tuning(zone_id)
        if venue is not None and venue.is_residential:
            available_lots.append(zone_id)

    return random.choice(available_lots) if available_lots else None


def _move_sim_to_new_household(aged_up_sim):
    household_manager = services.household_manager()
    source_household = aged_up_sim.household
    if household_manager is None or source_household is None:
        return False

    zone_id = _get_random_available_residential_lot()
    if zone_id is None:
        return False

    new_household = household_manager.create_household(aged_up_sim.account)
    if new_household is None:
        return False

    source_lot_cleared = False
    transfer_completed = False
    source_zone_id = source_household.home_zone_id
    try:
        new_household.set_household_lot_ownership(zone_id=zone_id)
        if source_household.household_size == 1:
            source_household.clear_household_lot_ownership()
            source_lot_cleared = True

        moved = household_manager.switch_sim_from_household_to_target_household(
            aged_up_sim, source_household, new_household
        )
        if not moved:
            raise RuntimeError("The Sim could not be transferred to the new household.")

        transfer_completed = True
        return True
    except Exception:
        if not transfer_completed and new_household.household_size == 0:
            new_household.clear_household_lot_ownership()
            new_household.destroy_household_if_empty()
        if source_lot_cleared and not transfer_completed and source_zone_id:
            source_household.set_household_lot_ownership(zone_id=source_zone_id)
        return False


def _move_young_adult_after_age_up(original, self, *args, **kwargs):
    result = original(self, *args, **kwargs)

    if (not self.is_young_adult and not self.is_adult) or (not self.species == Species.HUMAN) or (not self.spouse_sim_id is None):
        return result

    if is_noble_or_child_of_noble(self):
        log_notification(self, "A noble has aged up!")
        spouse = _find_noble_spouse(self)
        if spouse is not None:
            household = self.household
            household_manager = services.household_manager()
            if household is not None and household_manager is not None:
                source_household = spouse.household
                if source_household is not None:
                    if source_household is household:
                        _marry_sims(self, spouse)
                    else:
                        source_zone_id = source_household.home_zone_id
                        source_lot_cleared = False
                        if source_household.household_size == 1:
                            source_household.clear_household_lot_ownership()
                            source_lot_cleared = True
                        moved = household_manager.switch_sim_from_household_to_target_household(
                            spouse, source_household, household
                        )
                        if moved:
                            _marry_sims(self, spouse)
                        elif source_lot_cleared and source_household.home_zone_id == 0:
                            source_household.set_household_lot_ownership(
                                zone_id=source_zone_id
                            )
    else:
        _move_sim_to_new_household(self)

    return result


def _install_age_up_hook():
    original = SimInfo.advance_age
    if getattr(original, "_noble_career_age_up_hook", False):
        return

    def wrapped_advance_age(self, *args, **kwargs):
        return _move_young_adult_after_age_up(original, self, *args, **kwargs)

    wrapped_advance_age._noble_career_age_up_hook = True
    SimInfo.advance_age = wrapped_advance_age


_install_age_up_hook()
