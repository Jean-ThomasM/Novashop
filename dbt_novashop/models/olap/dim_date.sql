with bornes as (

    select
        min(date_vente) as premiere,
        max(date_vente) as derniere
    from {{ source('oltp', 'ventes') }}

),
jours as (
    select
        generate_series(premiere,derniere, interval '1day')::date as jour
    from bornes
    )

select
    to_char(jour, 'YYYYMMDD')::int as date_id,
    jour as date,
    extract(year from jour)::int as annee,
    extract(quarter from jour)::int as trimestre,
    extract(month from jour)::int as mois,
    extract(isodow from jour)::int as jour_semaine
from jours
