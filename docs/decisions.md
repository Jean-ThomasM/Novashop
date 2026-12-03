# Decisions

## Une base PostgreSQL, des schemas separes

La base `novashop` porte l'OLTP (schema `oltp`) et l'OLAP (schemas `olap` et `snapshots`).

- Raison : dbt lit les sources et ecrit l'entrepot avec une seule connexion. PostgreSQL ne permet
  pas de requeter une autre base sans extension (`postgres_fdw`).
- Acces : `analyst` n'a aucun droit sur les schemas `oltp` et `snapshots`.
- Limite : le brief parle de « deux bases ». `analyst` peut se connecter a `novashop`, mais ne peut
  rien lire de l'OLTP.
