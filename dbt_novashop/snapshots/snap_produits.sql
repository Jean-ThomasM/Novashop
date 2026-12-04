{% snapshot snap_produits %}

{{
    config(
        unique_key='produit_id',
        strategy='check',
        check_cols=['libelle','categorie_id','prix']
    )
}}

select * from {{ source('oltp', 'produits') }}

{% endsnapshot %}
