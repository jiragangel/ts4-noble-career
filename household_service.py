from career_service import getCareerInstance
import services # type: ignore
from sims.sim_info_types import Age, Gender, Species # type: ignore
from sims.household_enums import HouseholdChangeOrigin # type: ignore
from sims.sim_spawner import SimCreator, SimSpawner # type: ignore
import random
import lists
from tuning_ids import Constants
from utils import get_children_of_sim, get_full_name, get_world_lot_name, log_notification, write_to_log
from sims4.resources import Types # type: ignore

def add_golden_retrievers_to_households(output_func):
    try:
        breed_manager = services.get_instance_manager(Types.BREED)
        if breed_manager is None:
            output_func("Breed tuning manager not found.")
            return False

        golden_retriever_breeds = [
            breed
            for breed in breed_manager.types.values()
            if breed.breed_species == Species.DOG
            and "".join(
                character.lower()
                for character in breed.__name__
                if character.isalnum()
            ).endswith("goldenretriever")
        ]
        if len(golden_retriever_breeds) != 1:
            output_func(
                "Expected one Golden Retriever breed tuning, "
                f"found {len(golden_retriever_breeds)}."
            )
            return False

        breed = golden_retriever_breeds[0]
        household_manager = services.household_manager()
        if household_manager is None:
            output_func("Household manager not found.")
            return False

        created_count = 0
        error_count = 0
        for household in household_manager.get_all():
            if household is None:
                continue

            try:
                sim_creator = SimCreator(
                    age=Age.ADULT,
                    gender=random.choice((Gender.FEMALE, Gender.MALE)),
                    species=breed.breed_species,
                    additional_tags=(breed.breed_tag,),
                )
                sim_infos, _ = SimSpawner.create_sim_infos(
                    (sim_creator,),
                    household=household,
                    account=household.account,
                    generate_deterministic_sim=True,
                    zone_id=0,
                    creation_source="cheat: add_golden_retrievers_to_households",
                    skip_adding_to_household=True,
                    household_change_origin=(
                        HouseholdChangeOrigin.CHEAT_PETS_CREATE_PET_BREED
                    ),
                )
                sim_info = sim_infos[0]
                sim_info.assign_to_household(household)
                sim_info.save_sim()
                household.add_sim_info(
                    sim_info,
                    reason=HouseholdChangeOrigin.CHEAT_PETS_CREATE_PET_BREED,
                )
                household.save_data()
                created_count += 1
            except Exception as e:
                error_count += 1
                output_func(f"Error adding a Golden Retriever to a household: {e}")

        output_func(
            f"Added a Golden Retriever to {created_count} households. "
            f"Errors: {error_count}."
        )
        return error_count == 0
    except Exception as e:
        output_func(f"Error adding Golden Retrievers to households: {e}")
        return False

def update_all_household_funds(amount: int, output_func):
    household_manager = services.household_manager()
    count = 0
    for household in household_manager.get_all():
        try:
            household.funds.add(amount, 1)
            count += 1
        except Exception as e:
            output_func(f"Error updating household: {e}")
    output_func(f"Updated {count} households.")

def homeless_to_homes(output_func):
    try:
        household_manager = services.household_manager()
        persistence_service = services.get_persistence_service()
        venue_service = services.venue_service()
        if household_manager is None or persistence_service is None or venue_service is None:
            output_func("Household, persistence, or venue service not found.")
            return False

        households = list(household_manager.get_all())
        occupied_zone_ids = {
            household.home_zone_id
            for household in households
            if household is not None and household.home_zone_id
        }
        homeless_households = [
            household
            for household in households
            if household is not None
            and not household.hidden
            and household.household_size > 0
            and not household.home_zone_id
            # MAY DELETE IF INCORRECTLY IDENTIFIED
            and not any(sim_info.is_ghost for sim_info in household.sim_info_gen())
        ]
        vacant_lots = []
        for lot in persistence_service.get_lots_proto_buff_gen():
            zone_id = lot.zone_instance_id
            if not zone_id or zone_id in occupied_zone_ids:
                continue

            venue = venue_service.get_venue_tuning(zone_id)
            if venue is not None and venue.is_residential:
                vacant_lots.append(zone_id)

        random.shuffle(vacant_lots)

        moved_households = 0
        housed_sims = 0
        for household, zone_id in zip(homeless_households, vacant_lots):
            try:
                household.set_household_lot_ownership(zone_id=zone_id)
                moved_households += 1
                housed_sims += household.household_size
                output_func(
                    f"Moved {household.name} ({household.household_size} Sims) "
                    f"to residential lot {get_world_lot_name(zone_id)}."
                )
            except Exception as e:
                output_func(f"Error moving household {household.name}: {e}")

        remaining_households = len(homeless_households) - moved_households
        output_func(
            f"Housed {housed_sims} Sims in {moved_households} households. "
            f"{remaining_households} homeless households remain."
        )
        return True
    except Exception as e:
        output_func(f"Error moving homeless households into homes: {e}")
        return False

def move_unmarried_sims_to_homes(output_func, world_option="same"):
    try:
        world_option = world_option.lower()
        if world_option not in ("same", "diff"):
            output_func("Invalid world option. Use 'same' or 'diff'.")
            return False

        household_manager = services.household_manager()
        persistence_service = services.get_persistence_service()
        venue_service = services.venue_service()
        if household_manager is None or persistence_service is None or venue_service is None:
            output_func("Household, persistence, or venue service not found.")
            return False

        households = list(household_manager.get_all())
        occupied_zone_ids = {
            household.home_zone_id
            for household in households
            if household is not None and household.home_zone_id
        }
        vacant_lots_by_world = {}
        for lot in persistence_service.get_lots_proto_buff_gen():
            zone_id = lot.zone_instance_id
            if not zone_id or zone_id in occupied_zone_ids:
                continue

            zone_data = persistence_service.get_zone_proto_buff(zone_id)
            venue = venue_service.get_venue_tuning(zone_id)
            if zone_data is not None and venue is not None and venue.is_residential:
                vacant_lots_by_world.setdefault(zone_data.world_id, []).append(zone_id)

        moved_count = 0
        for household in households:
            if household is None or household.household_size == 0:
                continue

            household_sims = list(household.sim_info_gen())
            household_sim_ids = {sim_info.sim_id for sim_info in household_sims}
            has_married_couple = any(
                sim_info.spouse_sim_id in household_sim_ids
                and any(
                    other_sim_info.sim_id == sim_info.spouse_sim_id
                    and other_sim_info.spouse_sim_id == sim_info.sim_id
                    for other_sim_info in household_sims
                )
                for sim_info in household_sims
            )
            if not has_married_couple:
                continue

            source_zone_id = household.home_zone_id
            source_zone_data = (
                persistence_service.get_zone_proto_buff(source_zone_id)
                if source_zone_id
                else None
            )
            world_id = source_zone_data.world_id if source_zone_data is not None else None
            eligible_sims = [
                sim_info
                for sim_info in household_sims
                if sim_info.species == Species.HUMAN
                and (sim_info.is_young_adult or sim_info.is_adult or sim_info.is_elder)
                and not sim_info.spouse_sim_id
            ]

            for sim_info in eligible_sims:
                available_lots = vacant_lots_by_world.get(world_id, [])
                if world_option == "diff":
                    available_lots = [
                        zone_id
                        for lot_world_id, zone_ids in vacant_lots_by_world.items()
                        for zone_id in zone_ids
                    ]
                if not available_lots:
                    world_scope = "any world" if world_option == "diff" else "the same world"
                    output_func(
                        f"No available residential lot in {world_scope} for "
                        f"{sim_info.first_name} {sim_info.last_name}."
                    )
                    continue

                zone_id = available_lots[0]
                vacant_lots_by_world[
                    next(
                        lot_world_id
                        for lot_world_id, zone_ids in vacant_lots_by_world.items()
                        if zone_id in zone_ids
                    )
                ].remove(zone_id)
                new_household = household_manager.create_household(sim_info.account)
                if new_household is None:
                    output_func(
                        f"Could not create a household for "
                        f"{sim_info.first_name} {sim_info.last_name}."
                    )
                    available_lots.insert(0, zone_id)
                    continue

                source_lot_cleared = False
                transfer_completed = False
                try:
                    new_household.set_household_lot_ownership(zone_id=zone_id)
                    if household.household_size == 1:
                        household.clear_household_lot_ownership()
                        source_lot_cleared = True

                    moved = household_manager.switch_sim_from_household_to_target_household(
                        sim_info, household, new_household
                    )
                    if not moved:
                        raise RuntimeError("The Sim could not be transferred to the new household.")

                    transfer_completed = True
                    moved_count += 1
                    output_func(
                        f"Moved {sim_info.first_name} {sim_info.last_name} "
                        f"to residential lot {get_world_lot_name(zone_id)}."
                    )
                except Exception as e:
                    if not transfer_completed and new_household.household_size == 0:
                        new_household.clear_household_lot_ownership()
                        new_household.destroy_household_if_empty()
                    if source_lot_cleared and not transfer_completed:
                        household.set_household_lot_ownership(zone_id=source_zone_id)
                    if not transfer_completed:
                        available_lots.insert(0, zone_id)
                    output_func(
                        f"Error moving {sim_info.first_name} {sim_info.last_name}: {e}"
                    )

        output_func(f"Moved {moved_count} unmarried Sims into separate households.")
        return True
    except Exception as e:
        output_func(f"Error moving unmarried Sims into homes: {e}")
        return False

def move_young_adult_without_noble_parent(sim_info, output_func):
    try:
        if sim_info is None:
            output_func("Cannot process age-up for a missing Sim.")
            return False

        household_manager = services.household_manager()
        sim_info_manager = services.sim_info_manager()
        persistence_service = services.get_persistence_service()
        venue_service = services.venue_service()
        if (
            household_manager is None
            or sim_info_manager is None
            or persistence_service is None
            or venue_service is None
        ):
            return False

        source_household = sim_info.household
        if source_household is None:
            log_notification(sim_info,
                f"Could not process {sim_info.first_name} {sim_info.last_name}: "
                "current household not found."
            )
            return False

        parent_ids = (
            list(sim_info.genealogy.get_parent_sim_ids_gen())
            if sim_info.genealogy is not None
            else []
        )

        def find_vacant_lots(world_id=None):
            occupied_zone_ids = {
                household.home_zone_id
                for household in household_manager.get_all()
                if household is not None and household.home_zone_id
            }
            vacant_lots = []
            for lot in persistence_service.get_lots_proto_buff_gen():
                zone_id = lot.zone_instance_id
                if not zone_id or zone_id in occupied_zone_ids:
                    continue

                zone_data = persistence_service.get_zone_proto_buff(zone_id)
                venue = venue_service.get_venue_tuning(zone_id)
                if (
                    zone_data is not None
                    and venue is not None
                    and venue.is_residential
                    and (world_id is None or zone_data.world_id == world_id)
                ):
                    vacant_lots.append(zone_id)
            return vacant_lots

        def move_sim_to_household(moving_sim, target_household):
            current_household = moving_sim.household
            if current_household is target_household:
                return True

            moved = household_manager.switch_sim_from_household_to_target_household(
                moving_sim, current_household, target_household
            )
            if not moved:
                log_notification(sim_info,
                    f"Could not move {moving_sim.first_name} "
                    f"{moving_sim.last_name} to the target household."
                )
                return False
            return True

        def has_noble_career_or_parent(candidate):
            if getCareerInstance(candidate) is not None:
                return True

            if candidate.genealogy is None:
                return False

            for parent_id in candidate.genealogy.get_parent_sim_ids_gen():
                parent = sim_info_manager.get(parent_id)
                if parent is not None and getCareerInstance(parent) is not None:
                    return True

            return False

        def find_spouse_candidate():
            active_household_id = services.active_household_id()
            opposite_gender = {
                Gender.FEMALE: Gender.MALE,
                Gender.MALE: Gender.FEMALE,
            }.get(sim_info.gender)
            if opposite_gender is None:
                return None

            existing_spouse = get_spouse_info_by_id(sim_info.sim_id)
            if (
                existing_spouse is not None
                and (
                    existing_spouse.household is None
                    or existing_spouse.household.id != active_household_id
                )
                and existing_spouse.gender == opposite_gender
                and existing_spouse.is_young_adult
                and existing_spouse.species == Species.HUMAN
                and not existing_spouse.is_ghost
                and not has_noble_career_or_parent(existing_spouse)
            ):
                return existing_spouse
            if sim_info.spouse_sim_id:
                return None

            sim_child_ids = {
                child.sim_id for child in get_children_of_sim(sim_info)
            }
            sim_parent_ids = set(parent_ids)
            candidates = [
                candidate
                for candidate in sim_info_manager.get_all()
                if candidate is not None
                and candidate.sim_id != sim_info.sim_id
                and candidate.household is not None
                and candidate.household.id != active_household_id
                and candidate.gender == opposite_gender
                and candidate.is_young_adult
                and candidate.species == Species.HUMAN
                and not candidate.is_ghost
                and not has_noble_career_or_parent(candidate)
                and not candidate.spouse_sim_id
                and candidate.sim_id not in sim_parent_ids
                and candidate.sim_id not in sim_child_ids
                and get_full_name(candidate) != ""
                and not (
                    candidate.genealogy is not None
                    and sim_parent_ids.intersection(
                        candidate.genealogy.get_parent_sim_ids_gen()
                    )
                )
            ]
            return random.choice(candidates) if candidates else None

        def move_spouse_into_household(target_household, extra_message=""):
            spouse = find_spouse_candidate()
            if spouse is None:
                return False
            if spouse.household is None:
                log_notification(
                    sim_info,
                    f"Could not move spouse {spouse.first_name} "
                    f"{spouse.last_name}: current household not found.",
                )
                return False

            is_existing_spouse = spouse.sim_id == sim_info.spouse_sim_id
            married_bit = None
            if not is_existing_spouse:
                relationship_bit_manager = services.get_instance_manager(
                    Types.RELATIONSHIP_BIT
                )
                statistic_manager = services.get_instance_manager(Types.STATISTIC)
                if relationship_bit_manager is None or statistic_manager is None:
                    log_notification(
                        sim_info, "Could not load relationship managers for marriage."
                    )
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
                    log_notification(
                        sim_info, "Could not load relationship tuning for marriage."
                    )
                    return False

            spouse_household = spouse.household
            source_zone_id = spouse_household.home_zone_id
            source_lot_cleared = False
            spouse_moved = spouse_household is target_household
            marriage_started = False
            spouse_original_last_name = spouse.last_name
            try:
                if not spouse_moved:
                    if spouse_household.household_size == 1:
                        spouse_household.clear_household_lot_ownership()
                        source_lot_cleared = True
                    if not move_sim_to_household(spouse, target_household):
                        raise RuntimeError("The spouse could not be transferred.")
                    spouse_moved = True

                if not is_existing_spouse:
                    marriage_started = True
                    sim_info.relationship_tracker.add_relationship_bit(
                        spouse.sim_id, married_bit
                    )
                    sim_info.relationship_tracker.add_relationship_bit(
                        spouse.sim_id, has_met_bit
                    )
                    sim_info.relationship_tracker.set_relationship_score(
                        spouse.sim_id, 100, friendship_stat
                    )
                    sim_info.relationship_tracker.set_relationship_score(
                        spouse.sim_id, 100, romance_stat
                    )
                    spouse.last_name = sim_info.last_name

                if marriage_started:
                    female = sim_info if sim_info.gender == Gender.FEMALE else spouse
                    male = spouse if female is sim_info else sim_info
                    if female.gender == Gender.FEMALE and male.gender == Gender.MALE:
                        try:
                            pregnancy_tracker = getattr(female, "pregnancy_tracker", None)
                            if pregnancy_tracker is None:
                                log_notification(
                                    sim_info,
                                    f"Could not make {female.first_name} "
                                    f"{female.last_name} pregnant: pregnancy tracker not found.",
                                    female,
                                )
                            else:
                                is_pregnant = getattr(pregnancy_tracker, "is_pregnant", False)
                                if callable(is_pregnant):
                                    is_pregnant = is_pregnant()

                                if not is_pregnant:
                                    pregnancy_tracker.start_pregnancy(female, male)
                                    extra_message += f"\nMade {female.first_name} {female.last_name} pregnant."
                        except Exception as pregnancy_error:
                            log_notification(
                                sim_info,
                                f"Could not make {female.first_name} "
                                f"{female.last_name} pregnant: "
                                f"{pregnancy_error}",
                                female,
                            )

                log_notification(sim_info,
                    f"Moved spouse {spouse.first_name} {spouse.last_name} "
                    f"into household {target_household.name}.\n" + extra_message,
                    spouse
                )
                return True
            except Exception as e:
                spouse_returned = not spouse_moved
                if spouse_moved and spouse_household is not target_household:
                    try:
                        moved_back = (
                            household_manager.switch_sim_from_household_to_target_household(
                                spouse, target_household, spouse_household
                            )
                        )
                        if not moved_back:
                            raise RuntimeError(
                                "The spouse could not be returned to their household."
                            )
                        spouse_returned = True
                    except Exception as rollback_error:
                        log_notification(
                            sim_info,
                            f"Error rolling back spouse transfer for "
                            f"{spouse.first_name} {spouse.last_name}: "
                            f"{rollback_error}",
                        )
                if marriage_started:
                    try:
                        sim_info.relationship_tracker.remove_relationship_bit(
                            spouse.sim_id, married_bit
                        )
                        spouse.last_name = spouse_original_last_name
                    except Exception as rollback_error:
                        log_notification(
                            sim_info,
                            f"Error removing incomplete marriage for "
                            f"{sim_info.first_name} {sim_info.last_name}: "
                            f"{rollback_error}",
                        )
                if (
                    spouse_returned
                    and source_lot_cleared
                    and spouse_household.home_zone_id == 0
                ):
                    spouse_household.set_household_lot_ownership(
                        zone_id=source_zone_id
                    )
                log_notification(
                    sim_info,
                    f"Error moving and marrying {spouse.first_name} "
                    f"{spouse.last_name}: {e}",
                )
                return False

        def is_eldest_child_of_noble_parent():
            household_sims = list(source_household.sim_info_gen())
            household_sim_ids = {member.sim_id for member in household_sims}

            for parent_id in parent_ids:
                parent = sim_info_manager.get(parent_id)
                if parent is None or getCareerInstance(parent) is None:
                    continue

                children_in_household = [
                    child
                    for child in get_children_of_sim(parent)
                    if child.sim_id in household_sim_ids
                ]
                if not children_in_household:
                    continue

                age_ranks = {
                    Age.BABY: 0,
                    Age.INFANT: 1,
                    Age.TODDLER: 2,
                    Age.CHILD: 3,
                    Age.TEEN: 4,
                    Age.YOUNGADULT: 5,
                    Age.ADULT: 6,
                    Age.ELDER: 7,
                }
                sim_rank = age_ranks.get(sim_info.age, -1)
                sim_age = (sim_rank, getattr(sim_info, "age_progress", 0) or 0)
                oldest_age = max(
                    (
                        age_ranks.get(child.age, -1),
                        getattr(child, "age_progress", 0) or 0,
                    )
                    for child in children_in_household
                )
                if sim_info.sim_id in household_sim_ids and sim_age >= oldest_age:
                    return True
            return False

        if getCareerInstance(sim_info) is not None:
            source_zone_id = source_household.home_zone_id
            source_zone_data = (
                persistence_service.get_zone_proto_buff(source_zone_id)
                if source_zone_id
                else None
            )
            if source_zone_data is None:
                log_notification(sim_info,
                    f"Could not determine the current world for "
                    f"{sim_info.first_name} {sim_info.last_name}."
                )
                return False

            available_lots = find_vacant_lots(source_zone_data.world_id)
            if not available_lots:
                move_spouse_into_household(source_household, extra_message=f"No vacant residential lot found in the current world for {sim_info.first_name} {sim_info.last_name}.")
                return False

            new_household = household_manager.create_household(sim_info.account)
            if new_household is None:
                log_notification(sim_info,
                    f"Could not create a household for "
                    f"{sim_info.first_name} {sim_info.last_name}."
                )
                return False

            zone_id = available_lots[0]
            source_lot_cleared = False
            sim_moved = False
            try:
                new_household.set_household_lot_ownership(zone_id=zone_id)
                if source_household.household_size == 1:
                    source_household.clear_household_lot_ownership()
                    source_lot_cleared = True

                if not move_sim_to_household(sim_info, new_household):
                    raise RuntimeError("The aged-up Sim could not be transferred.")
                sim_moved = True
            except Exception:
                if not sim_moved and new_household.household_size == 0:
                    new_household.clear_household_lot_ownership()
                    new_household.destroy_household_if_empty()
                if source_lot_cleared and not sim_moved:
                    source_household.set_household_lot_ownership(
                        zone_id=source_zone_id
                    )
                raise

            log_notification(sim_info,
                f"Moved noble {sim_info.first_name} {sim_info.last_name} "
                f"to residential lot {get_world_lot_name(zone_id)}."
            )
            return move_spouse_into_household(new_household)

        noble_parent = False
        for parent_id in parent_ids:
            parent = sim_info_manager.get(parent_id)
            if parent is not None and getCareerInstance(parent) is not None:
                noble_parent = True
                break
        if noble_parent and is_eldest_child_of_noble_parent():
            log_notification(sim_info,
                f"Keeping eldest child {sim_info.first_name} "
                f"{sim_info.last_name} in the current household."
            )
            return move_spouse_into_household(source_household)

        if not noble_parent:
            eligible_humans = [
                member
                for member in source_household.sim_info_gen()
                if member is not None
                and member.species == Species.HUMAN
                and (member.is_young_adult or member.is_adult)
            ]
            if (
                len(eligible_humans) == 1
                and eligible_humans[0].sim_id == sim_info.sim_id
            ):
                log_notification(sim_info,
                    f"Keeping {sim_info.first_name} {sim_info.last_name} "
                    "because they are the last young adult or adult human."
                )
                return True

        available_lots = find_vacant_lots()
        if not available_lots:
            log_notification(sim_info,
                f"No vacant residential lot found for "
                f"{sim_info.first_name} {sim_info.last_name}."
            )
            return False

        new_household = household_manager.create_household(sim_info.account)
        if new_household is None:
            log_notification(sim_info,
                f"Could not create a household for "
                f"{sim_info.first_name} {sim_info.last_name}."
            )
            return False

        zone_id = available_lots[0]
        source_zone_id = source_household.home_zone_id
        source_lot_cleared = False
        sim_moved = False
        try:
            new_household.set_household_lot_ownership(zone_id=zone_id)
            if source_household.household_size == 1:
                source_household.clear_household_lot_ownership()
                source_lot_cleared = True

            if not move_sim_to_household(sim_info, new_household):
                raise RuntimeError("The aged-up Sim could not be transferred.")
            sim_moved = True
        except Exception:
            if not sim_moved and new_household.household_size == 0:
                new_household.clear_household_lot_ownership()
                new_household.destroy_household_if_empty()
            if source_lot_cleared and not sim_moved and source_zone_id:
                source_household.set_household_lot_ownership(
                    zone_id=source_zone_id
                )
            raise

        log_notification(sim_info,
            f"Moved {sim_info.first_name} {sim_info.last_name} "
            f"to residential lot {get_world_lot_name(zone_id)}."
        )
        return True
    except Exception as e:
        log_notification(sim_info,
            f"Error processing young adult age-up for "
            f"{getattr(sim_info, 'first_name', 'unknown')} "
            f"{getattr(sim_info, 'last_name', 'Sim')}: {e}"
        )
        return False

def find_and_move_adult_spouse(sim_info, output_func):
    if sim_info is None or sim_info.spouse_sim_id:
        return False

    household_manager = services.household_manager()
    sim_info_manager = services.sim_info_manager()
    target_household = sim_info.household
    if household_manager is None or sim_info_manager is None:
        output_func("Household or Sim info manager not found.")
        return False
    if target_household is None:
        output_func(
            f"Could not find a spouse for {sim_info.first_name} "
            f"{sim_info.last_name}: current household not found."
        )
        return False

    opposite_gender = {
        Gender.FEMALE: Gender.MALE,
        Gender.MALE: Gender.FEMALE,
    }.get(sim_info.gender)
    if opposite_gender is None:
        output_func(
            f"Could not find an opposite-sex spouse for "
            f"{sim_info.first_name} {sim_info.last_name}: "
            "the Sim's gender is not male or female."
        )
        return False

    candidates = [
        candidate
        for candidate in sim_info_manager.get_all()
        if candidate is not None
        and candidate.sim_id != sim_info.sim_id
        and candidate.household is not None
        and candidate.household.id != target_household.id
        and candidate.gender == opposite_gender
        and (candidate.is_young_adult or candidate.is_adult)
        and candidate.species == Species.HUMAN
        and not candidate.is_ghost
        and not candidate.spouse_sim_id
        and not get_children_of_sim(candidate)
    ]
    spouse = random.choice(candidates) if candidates else None
    if spouse is None:
        output_func(
            f"No eligible young adult or adult spouse found for "
            f"{sim_info.first_name} {sim_info.last_name}."
        )
        return False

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

    source_household = spouse.household
    source_zone_id = source_household.home_zone_id
    source_lot_cleared = False
    spouse_moved = False
    marriage_started = False
    spouse_original_last_name = spouse.last_name
    try:
        if source_household.household_size == 1:
            source_household.clear_household_lot_ownership()
            source_lot_cleared = True

        moved = household_manager.switch_sim_from_household_to_target_household(
            spouse, source_household, target_household
        )
        if not moved:
            raise RuntimeError("The spouse could not be transferred.")
        spouse_moved = True

        marriage_started = True
        sim_info.relationship_tracker.add_relationship_bit(
            spouse.sim_id, married_bit
        )
        sim_info.relationship_tracker.add_relationship_bit(
            spouse.sim_id, has_met_bit
        )
        sim_info.relationship_tracker.set_relationship_score(
            spouse.sim_id, 100, friendship_stat
        )
        sim_info.relationship_tracker.set_relationship_score(
            spouse.sim_id, 100, romance_stat
        )
        spouse.last_name = sim_info.last_name
        return True
    except Exception as e:
        if spouse_moved:
            try:
                moved_back = household_manager.switch_sim_from_household_to_target_household(
                    spouse, target_household, source_household
                )
                if not moved_back:
                    raise RuntimeError(
                        "The spouse could not be returned to their household."
                    )
            except Exception as rollback_error:
                output_func(
                    f"Error returning spouse {spouse.first_name} "
                    f"{spouse.last_name} to their household: {rollback_error}"
                )
        if marriage_started:
            try:
                sim_info.relationship_tracker.remove_relationship_bit(
                    spouse.sim_id, married_bit
                )
                spouse.last_name = spouse_original_last_name
            except Exception as rollback_error:
                output_func(f"Error removing incomplete marriage: {rollback_error}")
        if source_lot_cleared and source_household.home_zone_id == 0:
            source_household.set_household_lot_ownership(zone_id=source_zone_id)
        output_func(
            f"Error moving and marrying {spouse.first_name} "
            f"{spouse.last_name}: {e}"
        )
        return False

def get_spouse_info_by_id(sim_id):
    """
    Core function to safely retrieve a spouse's SimInfo object.
    """
    sim_info_manager = services.sim_info_manager()
    sim_info = sim_info_manager.get(sim_id)
    
    if sim_info is None:
        return None

    # Use the built-in spouse_sim_id property
    # This returns 0 if they are not married
    spouse_id = sim_info.spouse_sim_id
    
    if spouse_id:
        return sim_info_manager.get(spouse_id)
    
    return None

def _get_name_candidates(sim_info, is_royal = False):
    if is_royal:
        if sim_info.gender == Gender.FEMALE:
            return lists.get_royal_female_names()
        return lists.get_royal_male_names()

    if sim_info.gender == Gender.FEMALE:
        return lists.female_names
    return lists.male_names

def _get_surname_candidates(is_royal = False):
    if is_royal:
        return lists.get_royal_surnames()
    return lists.surnames

def _get_fallback_name_candidates():
    return (
        lists.female_names
        + lists.male_names
        + lists.get_royal_female_names()
        + lists.get_royal_male_names()
    )


def _get_fallback_surname_candidates():
    return lists.surnames + lists.get_royal_surnames()

def get_name(sim_info, is_royal = False):
    return random.choice(_get_name_candidates(sim_info, is_royal))

def _get_unique_name(candidates, used_names, fallback_candidates=()):
    unique_candidates = []
    seen_candidates = set()
    for candidate in candidates:
        normalized_candidate = candidate.strip().casefold()
        if normalized_candidate and normalized_candidate not in seen_candidates:
            unique_candidates.append(candidate)
            seen_candidates.add(normalized_candidate)

    if not unique_candidates:
        raise ValueError("No names available.")

    available_candidates = [
        candidate
        for candidate in unique_candidates
        if candidate.strip().casefold() not in used_names
    ]
    if not available_candidates:
        if callable(fallback_candidates):
            fallback_candidates = fallback_candidates()

        available_candidates = [
            candidate
            for candidate in fallback_candidates
            if candidate.strip().casefold() not in used_names
            and candidate.strip().casefold() not in seen_candidates
        ]

    if not available_candidates:
        raise ValueError("No unused names available in the configured name lists.")

    selected_name = random.choice(available_candidates)
    used_names.add(selected_name.strip().casefold())
    return selected_name

def get_surname(is_royal = False):
    return random.choice(_get_surname_candidates(is_royal))

def rename_married_sims(output):
    try:
        exempted_surnames = lists.get_exempted_surnames()
        processed_sim_ids = []
        count = 0
        error_count = 0

        all_sims = list(services.sim_info_manager().get_all())
        target_sim_ids = set()

        for candidate in all_sims:
            if candidate is None or candidate.last_name in exempted_surnames:
                continue

            spouse_info = get_spouse_info_by_id(candidate.sim_id)
            if not spouse_info:
                continue

            target_sim_ids.add(candidate.sim_id)
            target_sim_ids.add(spouse_info.sim_id)
            for child in get_children_of_sim(candidate):
                if not get_spouse_info_by_id(child.sim_id):
                    target_sim_ids.add(child.sim_id)

        used_first_names = {
            sim_info.first_name.strip().casefold()
            for sim_info in all_sims
            if sim_info is not None
            and sim_info.sim_id not in target_sim_ids
            and sim_info.first_name
        }
        used_surnames = {
            sim_info.last_name.strip().casefold()
            for sim_info in all_sims
            if sim_info is not None
            and sim_info.sim_id not in target_sim_ids
            and sim_info.last_name
        }

        for sim_info in all_sims:
            if sim_info is None or sim_info.last_name in exempted_surnames:
                continue

            if sim_info.sim_id in processed_sim_ids:
                continue

            sim_info_ci = getCareerInstance(sim_info)

            try:
                spouse_info = get_spouse_info_by_id(sim_info.sim_id)
                
                if spouse_info:
                    spouse_info_ci = getCareerInstance(spouse_info)
                    is_royal = (not sim_info_ci is None) or (not spouse_info_ci is None)

                    children_info = get_children_of_sim(sim_info)

                    for child in children_info:
                        child_info_ci = getCareerInstance(child)
                        if not child_info_ci is None:
                            is_royal = True
                            break

                    new_surname = _get_unique_name(
                        _get_surname_candidates(is_royal),
                        used_surnames,
                        _get_fallback_surname_candidates,
                    )
                    
                    sim_info.first_name = _get_unique_name(
                        _get_name_candidates(sim_info, is_royal),
                        used_first_names,
                        _get_fallback_name_candidates,
                    )
                    sim_info.last_name = new_surname
                    spouse_info.first_name = _get_unique_name(
                        _get_name_candidates(spouse_info, is_royal),
                        used_first_names,
                        _get_fallback_name_candidates,
                    )
                    spouse_info.last_name = new_surname
                    
                    processed_sim_ids.append(sim_info.sim_id)
                    processed_sim_ids.append(spouse_info.sim_id)
                    
                    count += 1

                    for child in children_info:
                        child_spouse_info = get_spouse_info_by_id(child.sim_id)
                        
                        if not child_spouse_info:
                            child.last_name = new_surname
                            child.first_name = _get_unique_name(
                                _get_name_candidates(child, is_royal),
                                used_first_names,
                                _get_fallback_name_candidates,
                            )
                            processed_sim_ids.append(child.sim_id)
                    
                    log_msg = f"SUCCESS: {new_surname} family"

                    sim_info.household.name = new_surname
                    output(log_msg)

            except Exception as e:
                output(f"ERR Sim {sim_info.sim_id}: {str(e)}")
                error_count += 1
        return True

    except Exception as e:
        output(f"Crash: {str(e)}")
        return False

def randomize_townie_unmarried(output):
    try:
        active_household_id = services.active_household_id()
        exempted_surnames = lists.get_exempted_surnames()
        
        count = 0
        error_count = 0

        all_sims = list(services.sim_info_manager().get_all())
        target_sims = [
            sim_info
            for sim_info in all_sims
            if sim_info is not None
            and hasattr(sim_info, 'sim_id')
            and sim_info.last_name not in exempted_surnames
            and (sim_info.is_young_adult or sim_info.is_adult)
            and not get_spouse_info_by_id(sim_info.sim_id)
        ]
        target_sim_ids = {sim_info.sim_id for sim_info in target_sims}
        used_first_names = {
            sim_info.first_name.strip().casefold()
            for sim_info in all_sims
            if sim_info is not None
            and sim_info.sim_id not in target_sim_ids
            and sim_info.first_name
        }
        used_surnames = {
            sim_info.last_name.strip().casefold()
            for sim_info in all_sims
            if sim_info is not None
            and sim_info.sim_id not in target_sim_ids
            and sim_info.last_name
        }

        for sim_info in target_sims:
            if sim_info is None or not hasattr(sim_info, 'sim_id'):
                continue

            try:
                sim_info_ci = getCareerInstance(sim_info)
                is_royal = not sim_info_ci is None
                new_surname = _get_unique_name(
                    _get_surname_candidates(is_royal),
                    used_surnames,
                    _get_fallback_surname_candidates,
                )
                new_firstname = _get_unique_name(
                    _get_name_candidates(sim_info, is_royal),
                    used_first_names,
                    _get_fallback_name_candidates,
                )
                    
                old_names = f"{sim_info.first_name} {sim_info.last_name}"
                
                sim_info.first_name = new_firstname
                sim_info.last_name = new_surname
                
                count += 1
                log_msg = f"SUCCESS: {old_names} -> {new_firstname} {new_surname}"
                output(log_msg)

            except Exception as e:
                output(f"ERR Sim {sim_info.sim_id}: {str(e)}")
                error_count += 1

        final_msg = f"Completed. Updated {count} couples. Errors: {error_count}"
        output(final_msg)
        return True

    except Exception as e:
        output(f"Crash: {str(e)}")
        return False
    