{% macro generate_schema_name(custom_schema_name, node) -%}
    {% set base = target.schema if custom_schema_name is none
                  else custom_schema_name | trim %}
    {{ var('schema_prefix', '') }}{{ base }}
{%- endmacro %}
