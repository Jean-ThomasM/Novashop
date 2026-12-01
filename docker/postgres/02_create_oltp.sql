\connect novashop;

CREATE TABLE oltp.categories (
    categorie_id    INT PRIMARY KEY,
    libelle         VARCHAR(255) NOT NULL CHECK (TRIM(libelle) <> ''),
    updated_at      TIMESTAMP NOT NULL,
    date_traitement TIMESTAMP NOT NULL
);

CREATE TABLE oltp.clients (
    client_id       INT PRIMARY KEY,
    nom             VARCHAR(100) NOT NULL CHECK (TRIM(nom) <> ''),
    prenom          VARCHAR(100) NOT NULL CHECK (TRIM(prenom) <> ''),
    email           VARCHAR(255) NOT NULL,
    telephone       VARCHAR(30) NULL,
    adresse         VARCHAR(255) NOT NULL,
    ville           VARCHAR(100) NOT NULL,
    code_postal     CHAR(5) NOT NULL CHECK (code_postal ~ '^[0-9]{5}$'),
    date_naissance  DATE NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    date_traitement TIMESTAMP NOT NULL
);

CREATE TABLE oltp.produits (
    produit_id      INT PRIMARY KEY,
    libelle         VARCHAR(255) NOT NULL CHECK (TRIM(libelle) <> ''),
    categorie_id    INT NOT NULL REFERENCES oltp.categories(categorie_id),
    prix            NUMERIC(10, 2) NOT NULL CHECK (prix > 0),
    updated_at      TIMESTAMP NOT NULL,
    date_traitement TIMESTAMP NOT NULL
);

CREATE TABLE oltp.ventes (
    vente_id        INT PRIMARY KEY,
    date_vente      TIMESTAMP NOT NULL,
    client_id       INT NOT NULL REFERENCES oltp.clients(client_id),
    produit_id      INT NOT NULL REFERENCES oltp.produits(produit_id),
    quantite        INT NOT NULL CHECK (quantite > 0),
    montant         NUMERIC(10, 2) NOT NULL CHECK (montant > 0),
    date_traitement TIMESTAMP NOT NULL
);

ALTER TABLE oltp.categories OWNER TO engineer;
ALTER TABLE oltp.clients OWNER TO engineer;
ALTER TABLE oltp.produits OWNER TO engineer;
ALTER TABLE oltp.ventes OWNER TO engineer;
