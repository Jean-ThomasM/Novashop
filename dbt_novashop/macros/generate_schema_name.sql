{#- Utilise le schema demande tel quel (olap, snapshots), sans prefixe du schema cible. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}
