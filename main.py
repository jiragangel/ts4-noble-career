import sims4.commands  # type: ignore
# Import our new modules
from celebrity_service import increase_fame_for_nobles
import age_up_service  # Registers the age-up hook.
import career_service
import social_service
import services # type: ignore
import household_service
import occult_service
import genetics
import utils
from utils import get_dynasty, get_full_name, iterate_over_clubs, iterate_over_dynasties

with open("C:/Users/jiraa/Documents/Electronic Arts/The Sims 4/Mods/jira_mod/output.txt", "w") as f:
    print("File cleared")

@sims4.commands.Command('increase_fame_for_nobles', command_type=sims4.commands.CommandType.Live)
def _increase_fame_for_nobles(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    increase_fame_for_nobles(output)

@sims4.commands.Command('randomize_nobles', command_type=sims4.commands.CommandType.Live)
def _randomize_nobles(name: str = '', _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    career_service.randomize_nobles(name, output)

@sims4.commands.Command('fix_nobles', command_type=sims4.commands.CommandType.Live)
def _fix_nobles(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    career_service.fix_nobles(output)

@sims4.commands.Command('add_random_career', command_type=sims4.commands.CommandType.Live)
def _add_random_career(last_name: str = '', _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    career_service.add_random_career(output)

@sims4.commands.Command('find_partner', command_type=sims4.commands.CommandType.Live)
def _find_partner(first_name: str = '', last_name: str = '', _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    social_service.find_and_marry_partner(first_name, last_name, output)

@sims4.commands.Command(
    'marry_and_move_sim',
    command_type=sims4.commands.CommandType.Cheat,
)
def _marry_and_move_sim(
    first_full_name: str = '',
    second_full_name: str = '',
    _connection=None,
):
    output = sims4.commands.CheatOutput(_connection)
    social_service.marry_and_move_sim(first_full_name, second_full_name, output)

@sims4.commands.Command('set_all_household_funds', command_type=sims4.commands.CommandType.Cheat)
def _set_all_household_funds(amount: int = 100000, _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    household_service.update_all_household_funds(amount, output)

@sims4.commands.Command('randomize_new_occults', command_type=sims4.commands.CommandType.Live)
def _randomize_new_occults(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    occult_service.randomize_occults(output)

@sims4.commands.Command('cleanup_hybrids', command_type=sims4.commands.CommandType.Live)
def _cleanup_hybrids(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    occult_service.cleanup_hybrids(output)

@sims4.commands.Command(
    'populate_unmarried_club',
    command_type=sims4.commands.CommandType.Live,
)
def _populate_unmarried_club(_connection=None):
    social_service.populate_unmarried_club(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('jira.help', command_type=sims4.commands.CommandType.Cheat)
def _jira_help(option: int = 0, *args, _connection=None):
    output = sims4.commands.CheatOutput(_connection)
    commands = [
        'increase_fame_for_nobles',
        'randomize_nobles [name]',
        'fix_nobles',
        'add_random_career [last_name]',
        'find_partner [first_name] [last_name]',
        'marry_and_move_sim "<first full name>" "<second full name>"',
        'set_all_household_funds [amount=100000]',
        'randomize_new_occults',
        'cleanup_hybrids',
        'populate_unmarried_club',
        'jira.help [option]',
        'rename_married_sims',
        'rename_unmarried_sims',
        'remove_aliens',
        'set_occult_per_family',
        'cleanup_hustler',
        'rename_dynasty_members',
        'iterate_sims_on_active_lot',
        'promote_to_queen_king',
        'randomize_married_monarchs',
        'count_households',
        'homeless_to_homes',
        'move_unmarried_sims_to_homes [same|diff=same]',
        'add_golden_retrievers_to_households',
    ]

    if option == 0:
        output('Available commands (run jira.help <number> to select one):')
        for index, command in enumerate(commands, start=1):
            output(f'{index}. {command}')
        return

    if option < 1 or option > len(commands):
        output(f'Invalid option. Choose a number from 1 to {len(commands)}.')
        return

    command_handlers = {
        'increase_fame_for_nobles': _increase_fame_for_nobles,
        'randomize_nobles [name]': _randomize_nobles,
        'fix_nobles': _fix_nobles,
        'add_random_career [last_name]': _add_random_career,
        'find_partner [first_name] [last_name]': _find_partner,
        'marry_and_move_sim "<first full name>" "<second full name>"': _marry_and_move_sim,
        'set_all_household_funds [amount=100000]': _set_all_household_funds,
        'randomize_new_occults': _randomize_new_occults,
        'cleanup_hybrids': _cleanup_hybrids,
        'populate_unmarried_club': _populate_unmarried_club,
        'jira.help [option]': _jira_help,
        'rename_married_sims': _randomize_townie_marriage_names,
        'rename_unmarried_sims': _rename_unmarried_sims,
        'remove_aliens': _remove_aliens,
        'set_occult_per_family': _set_occult_per_family,
        'cleanup_hustler': _cleanup_hustler,
        'rename_dynasty_members': _rename_dynasty_members,
        'iterate_sims_on_active_lot': _iterate_sims_on_active_lot,
        'promote_to_queen_king': _promote_to_queen_king,
        'randomize_married_monarchs': _randomize_married_monarchs,
        'count_households': count_households_command,
        'homeless_to_homes': _homeless_to_homes,
        'move_unmarried_sims_to_homes [same|diff=same]': _move_unmarried_sims_to_homes,
        'add_golden_retrievers_to_households': _add_golden_retrievers_to_households,
    }

    selected_command = commands[option - 1]
    output(f'Running: {selected_command}')
    handler = command_handlers[selected_command]
    if selected_command == 'cleanup_hustler':
        handler()
    elif selected_command == 'jira.help [option]':
        handler(*args, _connection=_connection)
    else:
        handler(*args, _connection=_connection)

@sims4.commands.Command('rename_married_sims', command_type=sims4.commands.CommandType.Live)
def _randomize_townie_marriage_names(_connection=None):
    household_service.rename_married_sims(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('rename_unmarried_sims', command_type=sims4.commands.CommandType.Live)
def _rename_unmarried_sims(_connection=None):
    household_service.randomize_townie_unmarried(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('remove_aliens', command_type=sims4.commands.CommandType.Live)
def _remove_aliens(_connection=None):
    occult_service.remove_aliens(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('set_occult_per_family', command_type=sims4.commands.CommandType.Live)
def _set_occult_per_family(_connection=None):
    occult_service.set_occult_per_family(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('cleanup_hustler', command_type=sims4.commands.CommandType.Live)
def _cleanup_hustler():
    utils.cleanup_hustler()

@sims4.commands.Command('rename_dynasty_members', command_type=sims4.commands.CommandType.Live)
def _rename_dynasty_members(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    sim_info_manager = services.sim_info_manager()

    for sim_info in sim_info_manager.get_all():
        dynasty = get_dynasty(sim_info)

        if not dynasty is None:
            output(f"Dynasty found for {get_full_name(sim_info)}: {dynasty}")
            sim_info.last_name = dynasty

@sims4.commands.Command('iterate_over_dynasties', command_type=sims4.commands.CommandType.Live)
def _iterate_over_dynasties(_connection=None):
    iterate_over_dynasties(sims4.commands.CheatOutput(_connection));

@sims4.commands.Command('iterate_over_clubs', command_type=sims4.commands.CommandType.Live)
def _iterate_over_clubs(_connection=None):
    iterate_over_clubs(sims4.commands.CheatOutput(_connection));

@sims4.commands.Command('iterate_sims_on_active_lot', command_type=sims4.commands.CommandType.Live)
def _iterate_sims_on_active_lot(_connection=None):
    career_service.iterate_sims_on_active_lot(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('promote_to_queen_king', command_type=sims4.commands.CommandType.Live)
def _promote_to_queen_king(_connection=None):
    genetics.promote_to_queen_king(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command(
    'randomize_married_monarchs',
    command_type=sims4.commands.CommandType.Cheat,
)
def _randomize_married_monarchs(_connection=None):
    genetics.randomize_married_monarchs(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('count_households', command_type=sims4.commands.CommandType.Live)
def count_households_command(_connection=None):
    output = sims4.commands.CheatOutput(_connection)
    
    # Access the household manager service
    household_manager = services.household_manager()
    if household_manager is None:
        output("Household manager not found.")
        return

    # Get all households (returns a list/generator of Household objects)
    households = household_manager.get_all()
    
    output(f"Total Households: {len(households)}")
    total_sims = sum(household.household_size for household in households)
    output(f"Total Sims in all Households: {total_sims}")
    
    for household in households:
        # household.name gives the household name
        # household.member_count gives the total Sims count in the household
        name = household.name
        size = household.household_size

        if size >= 8:
            output(f"Household: {name} | Size: {size}")
            utils.write_to_log(f"Household: {name} | Size: {size}")

@sims4.commands.Command('homeless_to_homes', command_type=sims4.commands.CommandType.Live)
def _homeless_to_homes(_connection=None):
    household_service.homeless_to_homes(sims4.commands.CheatOutput(_connection))

@sims4.commands.Command('move_unmarried_sims_to_homes', command_type=sims4.commands.CommandType.Cheat)
def _move_unmarried_sims_to_homes(world_option: str = 'same', _connection=None):
    household_service.move_unmarried_sims_to_homes(
        sims4.commands.CheatOutput(_connection), world_option
    )

@sims4.commands.Command(
    'add_golden_retrievers_to_households',
    command_type=sims4.commands.CommandType.Cheat,
)
def _add_golden_retrievers_to_households(_connection=None):
    household_service.add_golden_retrievers_to_households(
        sims4.commands.CheatOutput(_connection)
    )