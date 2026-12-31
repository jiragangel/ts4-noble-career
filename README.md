# Young Adult Age-Up Household Flow

`move_young_adult_without_noble_parent` processes the Sim after they age up to
young adult. Vacant lots are limited to residential lots. A spouse candidate
must be a human young adult of the opposite sex with neither a noble career
nor a parent with a noble career; an existing eligible spouse is preferred,
otherwise an eligible unmarried Sim who is not a parent, child, or sibling is
selected and married.

```mermaid
flowchart TD
    A["A Sim ages up to young adult"] --> B{"Has a noble career?"}
    B -- Yes --> C["Find a vacant residential lot in the current world"]
    C --> D{"Lot and new household available?"}
    D -- No --> X["Report failure; do not move"]
    D -- Yes --> E["Move Sim into the new household"]
    E --> F["Find an opposite-sex human young adult spouse\nwithout a noble career or noble-career parent"]
    F --> G{"Eligible spouse found and\nmarriage tuning available?"}
    G -- Yes --> H["Move spouse into household and marry them"]
    G -- No --> I["Report that no eligible spouse was found"]

    B -- No --> J{"Does a parent have a noble career?"}
    J -- Yes --> K{"Is the Sim the eldest child\namong that parent's children in this household?"}
    K -- Yes --> L["Keep Sim in the current household"]
    L --> M["Find eligible spouse, move them in, and marry them"]
    K -- No --> N["Move Sim to a vacant residential lot\non any world"]

    J -- No --> O{"Is this the only human young adult or adult\nin the current household?"}
    O -- Yes --> P["Keep Sim in the current household"]
    O -- No --> N
```

## Club Population

Run `populate_clubs` to update `The Marriage Market`, `The Young Society`,
`The Royal Crown`, and `The Noble Assembly`. Each club removes members who do
not meet its eligibility rule and adds all matching Sims. `The Marriage
Market` is for human teens, young adults, and adults who are neither married
nor parents and are not nobles or children of nobles. `The Young Society` is
limited to eligible human teens, `The Royal Crown` to Sims with a Noble career
at level 9 or higher, and `The Noble Assembly` to Sims with a Noble career at
a level other than 9.

## Marry and Move Sims

Run `marry_and_move_sim "<first full name>" "<second full name>"` to marry
the two matching Sims and move the second Sim into the first Sim's household.
Quote each full name so names containing spaces are passed as one argument.
The command reports an error rather than choosing arbitrarily if a full name
matches multiple Sims.
