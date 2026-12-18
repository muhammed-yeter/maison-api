IF DB_ID(N'MaisonShop') IS NULL
    CREATE DATABASE MaisonShop;
GO

USE MaisonShop;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

DROP VIEW IF EXISTS dbo.OrdersWithTotals;
DROP VIEW IF EXISTS dbo.ProductRatings;
DROP VIEW IF EXISTS dbo.PromoCodeUses;
DROP VIEW IF EXISTS dbo.ContactFormActivity;
DROP TABLE IF EXISTS dbo.InfoPageLines;
DROP TABLE IF EXISTS dbo.InfoPageSections;
DROP TABLE IF EXISTS dbo.SizeGuideCells;
DROP TABLE IF EXISTS dbo.SizeGuideColumns;
DROP TABLE IF EXISTS dbo.HomeBanners;
DROP TABLE IF EXISTS dbo.SizeGuideTables;
DROP TABLE IF EXISTS dbo.InfoPages;
DROP TABLE IF EXISTS dbo.ProductReviews;
DROP TABLE IF EXISTS dbo.Notifications;
DROP TABLE IF EXISTS dbo.ContactFormReplies;
DROP TABLE IF EXISTS dbo.ContactForms;
DROP TABLE IF EXISTS dbo.OrderStatusHistory;
DROP TABLE IF EXISTS dbo.OrderItems;
DROP TABLE IF EXISTS dbo.Orders;
DROP TABLE IF EXISTS dbo.PromoCodes;
DROP TABLE IF EXISTS dbo.WishlistItems;
DROP TABLE IF EXISTS dbo.CartItems;
DROP TABLE IF EXISTS dbo.Carts;
DROP TABLE IF EXISTS dbo.NewsletterSubscriptions;
DROP TABLE IF EXISTS dbo.UserSessions;
DROP TABLE IF EXISTS dbo.UserAddresses;
DROP TABLE IF EXISTS dbo.Users;
DROP TABLE IF EXISTS dbo.CollectionProducts;
DROP TABLE IF EXISTS dbo.CollectionStory;
DROP TABLE IF EXISTS dbo.Collections;
DROP TABLE IF EXISTS dbo.ProductDetails;
DROP TABLE IF EXISTS dbo.ColourImages;
DROP TABLE IF EXISTS dbo.ProductImages;
DROP TABLE IF EXISTS dbo.ProductVariants;
DROP TABLE IF EXISTS dbo.ProductColours;
DROP TABLE IF EXISTS dbo.ProductSizes;
DROP TABLE IF EXISTS dbo.Products;
DROP TABLE IF EXISTS dbo.Categories;
DROP TABLE IF EXISTS dbo.Pictures;
DROP TABLE IF EXISTS dbo.StoreSettings;
GO

CREATE TABLE dbo.Pictures (
    id    INT IDENTITY(1,1) CONSTRAINT PK_Pictures PRIMARY KEY,
    url          NVARCHAR(400) NOT NULL CONSTRAINT UQ_Pictures_Url UNIQUE,
    width        INT           NOT NULL CONSTRAINT CK_Pictures_Width CHECK (width > 0),
    height       INT           NOT NULL CONSTRAINT CK_Pictures_Height CHECK (height > 0)
);

CREATE TABLE dbo.Categories (
    id   INT IDENTITY(1,1) CONSTRAINT PK_Categories PRIMARY KEY,
    name         NVARCHAR(80)  NOT NULL,
    blurb        NVARCHAR(400) NOT NULL CONSTRAINT DF_Categories_Blurb DEFAULT N'',
    sort_order    INT           NOT NULL CONSTRAINT DF_Categories_Sort DEFAULT 0
);

CREATE TABLE dbo.Products (
    id    INT IDENTITY(1,1) CONSTRAINT PK_Products PRIMARY KEY,
    name         NVARCHAR(160) NOT NULL,
    category_id   INT           NOT NULL CONSTRAINT FK_Products_Categories REFERENCES dbo.Categories(id),
    gender       NVARCHAR(10)  NOT NULL CONSTRAINT CK_Products_Gender CHECK (gender IN (N'women', N'men', N'unisex')),
    price        DECIMAL(10,2) NOT NULL CONSTRAINT CK_Products_Price CHECK (price >= 0),
    discount_type   NVARCHAR(10)  NULL CONSTRAINT CK_Products_DiscountType CHECK (discount_type IN (N'price', N'percentage')),
    discount_amount DECIMAL(10,2) NULL,
    description  NVARCHAR(2000) NOT NULL CONSTRAINT DF_Products_Desc DEFAULT N'',
    care         NVARCHAR(400)  NOT NULL CONSTRAINT DF_Products_Care DEFAULT N'',
    is_new        BIT           NOT NULL CONSTRAINT DF_Products_IsNew DEFAULT 0,
    is_active     BIT           NOT NULL CONSTRAINT DF_Products_IsActive DEFAULT 1,
    created_at    DATETIME2(0)  NOT NULL CONSTRAINT DF_Products_Created DEFAULT SYSUTCDATETIME(),
    CONSTRAINT CK_Products_Discount CHECK (
        (discount_type IS NULL AND discount_amount IS NULL)
        OR (discount_type = N'price' AND discount_amount > 0 AND discount_amount < price)
        OR (discount_type = N'percentage' AND discount_amount > 0 AND discount_amount < 100))
);
CREATE INDEX IX_Products_Category ON dbo.Products(category_id) INCLUDE (price, gender, is_new);
CREATE INDEX IX_Products_Price    ON dbo.Products(price);

CREATE TABLE dbo.ProductSizes (
    product_id    INT          NOT NULL CONSTRAINT FK_ProductSizes_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    size         NVARCHAR(20) NOT NULL,
    sort_order    INT          NOT NULL,
    CONSTRAINT PK_ProductSizes PRIMARY KEY (product_id, size)
);

CREATE TABLE dbo.ProductColours (
    id      INT IDENTITY(1,1) CONSTRAINT PK_ProductColours PRIMARY KEY,
    product_id     INT           NOT NULL CONSTRAINT FK_ProductColours_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    name          NVARCHAR(60)  NOT NULL,
    hex           CHAR(7)       NOT NULL,
    is_main        BIT           NOT NULL CONSTRAINT DF_ProductColours_Main DEFAULT 0,
    price_override DECIMAL(10,2) NULL,
    sort_order     INT           NOT NULL CONSTRAINT DF_ProductColours_Sort DEFAULT 0,
    CONSTRAINT UQ_ProductColours_Name UNIQUE (product_id, name)
);
CREATE UNIQUE INDEX UX_ProductColours_Main ON dbo.ProductColours(product_id) WHERE is_main = 1;

CREATE TABLE dbo.ProductVariants (
    id    INT IDENTITY(1,1) CONSTRAINT PK_ProductVariants PRIMARY KEY,
    colour_id     INT           NOT NULL CONSTRAINT FK_ProductVariants_Colours REFERENCES dbo.ProductColours(id) ON DELETE CASCADE,
    size         NVARCHAR(20)  NOT NULL,
    sku          NVARCHAR(40)  NOT NULL CONSTRAINT UQ_ProductVariants_Sku UNIQUE,
    stock        INT           NOT NULL CONSTRAINT DF_ProductVariants_Stock DEFAULT 0
                               CONSTRAINT CK_ProductVariants_Stock CHECK (stock >= 0),
    CONSTRAINT UQ_ProductVariants_ColourSize UNIQUE (colour_id, size)
);

CREATE TABLE dbo.ProductImages (
    id      INT IDENTITY(1,1) CONSTRAINT PK_ProductImages PRIMARY KEY,
    product_id    INT           NOT NULL CONSTRAINT FK_ProductImages_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    picture_id    INT           NOT NULL CONSTRAINT FK_ProductImages_Pictures REFERENCES dbo.Pictures(id),
    alt          NVARCHAR(300) NOT NULL CONSTRAINT DF_ProductImages_Alt DEFAULT N'',
    fit_to_box   BIT           NOT NULL CONSTRAINT DF_ProductImages_Fit DEFAULT 0,
    sort_order    INT           NOT NULL CONSTRAINT DF_ProductImages_Sort DEFAULT 0
);
CREATE INDEX IX_ProductImages_Product ON dbo.ProductImages(product_id, sort_order);

CREATE TABLE dbo.ColourImages (
    id      INT IDENTITY(1,1) CONSTRAINT PK_ColourImages PRIMARY KEY,
    colour_id     INT           NOT NULL CONSTRAINT FK_ColourImages_Colours REFERENCES dbo.ProductColours(id) ON DELETE CASCADE,
    picture_id    INT           NOT NULL CONSTRAINT FK_ColourImages_Pictures REFERENCES dbo.Pictures(id),
    alt          NVARCHAR(300) NOT NULL CONSTRAINT DF_ColourImages_Alt DEFAULT N'',
    fit_to_box   BIT           NOT NULL CONSTRAINT DF_ColourImages_Fit DEFAULT 0,
    sort_order    INT           NOT NULL CONSTRAINT DF_ColourImages_Sort DEFAULT 0
);
CREATE INDEX IX_ColourImages_Colour ON dbo.ColourImages(colour_id, sort_order);

CREATE TABLE dbo.ProductDetails (
    product_id    INT           NOT NULL CONSTRAINT FK_ProductDetails_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    sort_order    INT           NOT NULL,
    text         NVARCHAR(300) NOT NULL,
    CONSTRAINT PK_ProductDetails PRIMARY KEY (product_id, sort_order)
);

CREATE TABLE dbo.ProductReviews (
    id     INT IDENTITY(1,1) CONSTRAINT PK_ProductReviews PRIMARY KEY,
    product_id    INT           NOT NULL CONSTRAINT FK_ProductReviews_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    author       NVARCHAR(80)  NOT NULL,
    rating       TINYINT       NOT NULL CONSTRAINT CK_ProductReviews_Rating CHECK (rating BETWEEN 1 AND 5),
    title        NVARCHAR(160) NOT NULL,
    body         NVARCHAR(2000) NOT NULL,
    user_id       INT           NULL,
    status       NVARCHAR(10)  NOT NULL CONSTRAINT DF_ProductReviews_Status DEFAULT N'approved'
                               CONSTRAINT CK_ProductReviews_Status CHECK (status IN (N'pending', N'approved', N'hidden')),
    created_at    DATETIME2(0)  NOT NULL CONSTRAINT DF_ProductReviews_Created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_ProductReviews_Product ON dbo.ProductReviews(product_id, status) INCLUDE (rating, created_at);
CREATE INDEX IX_ProductReviews_Status ON dbo.ProductReviews(status, created_at DESC);
CREATE UNIQUE INDEX UX_ProductReviews_User ON dbo.ProductReviews(product_id, user_id) WHERE user_id IS NOT NULL;

CREATE TABLE dbo.Collections (
    id INT IDENTITY(1,1) CONSTRAINT PK_Collections PRIMARY KEY,
    name         NVARCHAR(120) NOT NULL,
    kicker       NVARCHAR(120) NOT NULL CONSTRAINT DF_Collections_Kicker DEFAULT N'',
    intro        NVARCHAR(600) NOT NULL CONSTRAINT DF_Collections_Intro DEFAULT N'',
    hero_picture_id INT          NOT NULL CONSTRAINT FK_Collections_Pictures REFERENCES dbo.Pictures(id),
    hero_alt      NVARCHAR(300) NOT NULL CONSTRAINT DF_Collections_HeroAlt DEFAULT N'',
    hero_fit_to_box BIT          NOT NULL CONSTRAINT DF_Collections_HeroFit DEFAULT 0,
    sort_order    INT           NOT NULL CONSTRAINT DF_Collections_Sort DEFAULT 0,
    is_published  BIT           NOT NULL CONSTRAINT DF_Collections_Published DEFAULT 1,
    published_at  DATETIME2(3)  NULL
);

CREATE TABLE dbo.CollectionStory (
    collection_id INT            NOT NULL CONSTRAINT FK_CollectionStory_Collections REFERENCES dbo.Collections(id) ON DELETE CASCADE,
    sort_order    INT            NOT NULL,
    paragraph    NVARCHAR(1000) NOT NULL,
    CONSTRAINT PK_CollectionStory PRIMARY KEY (collection_id, sort_order)
);

CREATE TABLE dbo.CollectionProducts (
    collection_id INT NOT NULL CONSTRAINT FK_CollectionProducts_Collections REFERENCES dbo.Collections(id) ON DELETE CASCADE,
    product_id    INT NOT NULL CONSTRAINT FK_CollectionProducts_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    sort_order    INT NOT NULL,
    CONSTRAINT PK_CollectionProducts PRIMARY KEY (collection_id, product_id)
);
CREATE INDEX IX_CollectionProducts_Product ON dbo.CollectionProducts(product_id);
GO

CREATE TRIGGER dbo.TR_ProductVariants_Size ON dbo.ProductVariants AFTER INSERT, UPDATE AS
BEGIN
    SET NOCOUNT ON;
    IF NOT (UPDATE(colour_id) OR UPDATE(size)) RETURN;
    IF EXISTS (SELECT 1 FROM inserted i JOIN dbo.ProductColours c ON c.id = i.colour_id
               WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductSizes s WHERE s.product_id = c.product_id AND s.size = i.size))
        THROW 50001, N'A variant''s size must be one of its product''s sizes.', 1;
END;
GO

CREATE TABLE dbo.Users (
    id        INT IDENTITY(1,1) CONSTRAINT PK_Users PRIMARY KEY,
    email         NVARCHAR(254) NOT NULL,
    password_hash  NVARCHAR(255) NOT NULL,
    first_name     NVARCHAR(80)  NOT NULL,
    last_name      NVARCHAR(80)  NOT NULL,
    phone         NVARCHAR(40)  NOT NULL CONSTRAINT DF_Users_Phone DEFAULT N'',
    size_letter    NVARCHAR(10)  NULL,
    size_waist     NVARCHAR(10)  NULL,
    role          NVARCHAR(10)  NOT NULL CONSTRAINT DF_Users_Role DEFAULT N'customer'
                                CONSTRAINT CK_Users_Role CHECK (role IN (N'customer', N'admin')),
    blocked_at     DATETIME2(0)  NULL,
    is_blocked     AS CAST(CASE WHEN blocked_at IS NULL THEN 0 ELSE 1 END AS BIT),
    blocked_reason NVARCHAR(300) NOT NULL CONSTRAINT DF_Users_BlockedReason DEFAULT N'',
    created_at     DATETIME2(0)  NOT NULL CONSTRAINT DF_Users_Created DEFAULT SYSUTCDATETIME(),
    updated_at     DATETIME2(0)  NOT NULL CONSTRAINT DF_Users_Updated DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_Users_Email UNIQUE (email)
);

CREATE TABLE dbo.UserSessions (
    id     UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_UserSessions PRIMARY KEY,
    user_id        INT          NOT NULL CONSTRAINT FK_UserSessions_Users REFERENCES dbo.Users(id) ON DELETE CASCADE,
    expires_at     DATETIME2(0) NOT NULL,
    created_at     DATETIME2(0) NOT NULL CONSTRAINT DF_UserSessions_Created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_UserSessions_User ON dbo.UserSessions(user_id, expires_at);

ALTER TABLE dbo.ProductReviews ADD CONSTRAINT FK_ProductReviews_Users
    FOREIGN KEY (user_id) REFERENCES dbo.Users(id) ON DELETE SET NULL;

CREATE TABLE dbo.UserAddresses (
    id     INT IDENTITY(1,1) CONSTRAINT PK_UserAddresses PRIMARY KEY,
    user_id        INT           NOT NULL CONSTRAINT FK_UserAddresses_Users REFERENCES dbo.Users(id) ON DELETE CASCADE,
    label         NVARCHAR(60)  NOT NULL,
    first_name     NVARCHAR(80)  NOT NULL,
    last_name      NVARCHAR(80)  NOT NULL,
    phone         NVARCHAR(40)  NOT NULL CONSTRAINT DF_UserAddresses_Phone DEFAULT N'',
    address_line   NVARCHAR(300) NOT NULL,
    city          NVARCHAR(120) NOT NULL,
    postcode      NVARCHAR(20)  NOT NULL,
    country       NVARCHAR(80)  NOT NULL,
    is_default     BIT           NOT NULL CONSTRAINT DF_UserAddresses_Default DEFAULT 0,
    created_at     DATETIME2(0)  NOT NULL CONSTRAINT DF_UserAddresses_Created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_UserAddresses_User ON dbo.UserAddresses(user_id);
CREATE UNIQUE INDEX UX_UserAddresses_Default ON dbo.UserAddresses(user_id) WHERE is_default = 1;

CREATE TABLE dbo.NewsletterSubscriptions (
    id INT IDENTITY(1,1) CONSTRAINT PK_NewsletterSubscriptions PRIMARY KEY,
    email          NVARCHAR(254) NOT NULL CONSTRAINT UQ_NewsletterSubscriptions_Email UNIQUE,
    created_at      DATETIME2(0)  NOT NULL CONSTRAINT DF_NewsletterSubscriptions_Created DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE dbo.Carts (
    id        INT IDENTITY(1,1) CONSTRAINT PK_Carts PRIMARY KEY,
    user_id        INT          NOT NULL CONSTRAINT FK_Carts_Users REFERENCES dbo.Users(id) ON DELETE CASCADE,
    created_at     DATETIME2(0) NOT NULL CONSTRAINT DF_Carts_Created DEFAULT SYSUTCDATETIME(),
    updated_at     DATETIME2(0) NOT NULL CONSTRAINT DF_Carts_Updated DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_Carts_User UNIQUE (user_id)
);

CREATE TABLE dbo.CartItems (
    id    INT IDENTITY(1,1) CONSTRAINT PK_CartItems PRIMARY KEY,
    cart_id        INT          NOT NULL CONSTRAINT FK_CartItems_Carts REFERENCES dbo.Carts(id) ON DELETE CASCADE,
    variant_id     INT          NOT NULL CONSTRAINT FK_CartItems_Variants REFERENCES dbo.ProductVariants(id),
    quantity      INT          NOT NULL CONSTRAINT CK_CartItems_Quantity CHECK (quantity BETWEEN 1 AND 10),
    added_at       DATETIME2(3) NOT NULL CONSTRAINT DF_CartItems_Added DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_CartItems_Variant UNIQUE (cart_id, variant_id)
);

CREATE TABLE dbo.WishlistItems (
    user_id        INT          NOT NULL CONSTRAINT FK_WishlistItems_Users REFERENCES dbo.Users(id) ON DELETE CASCADE,
    product_id     INT          NOT NULL CONSTRAINT FK_WishlistItems_Products REFERENCES dbo.Products(id) ON DELETE CASCADE,
    added_at       DATETIME2(3) NOT NULL CONSTRAINT DF_WishlistItems_Added DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_WishlistItems PRIMARY KEY (user_id, product_id)
);
GO

CREATE TABLE dbo.StoreSettings (
    id  TINYINT       NOT NULL CONSTRAINT PK_StoreSettings PRIMARY KEY
                                   CONSTRAINT CK_StoreSettings_SingleRow CHECK (id = 1),
    store_name        NVARCHAR(80)  NOT NULL,
    currency         CHAR(3)       NOT NULL CONSTRAINT CK_StoreSettings_Currency CHECK (currency LIKE '[A-Z][A-Z][A-Z]'),
    free_shipping_from DECIMAL(10,2) NOT NULL CONSTRAINT CK_StoreSettings_Free CHECK (free_shipping_from >= 0),
    shipping_standard DECIMAL(10,2) NOT NULL CONSTRAINT CK_StoreSettings_Standard CHECK (shipping_standard >= 0),
    shipping_express  DECIMAL(10,2) NOT NULL CONSTRAINT CK_StoreSettings_Express CHECK (shipping_express >= 0),
    returns_days      INT           NOT NULL CONSTRAINT CK_StoreSettings_Returns CHECK (returns_days BETWEEN 0 AND 365),
    low_stock_at       INT           NOT NULL CONSTRAINT DF_StoreSettings_LowStock DEFAULT 3
                                   CONSTRAINT CK_StoreSettings_LowStock CHECK (low_stock_at BETWEEN 0 AND 100),
    updated_at        DATETIME2(3)  NOT NULL CONSTRAINT DF_StoreSettings_Updated DEFAULT SYSUTCDATETIME()
);
INSERT dbo.StoreSettings (id, store_name, currency, free_shipping_from, shipping_standard, shipping_express, returns_days)
VALUES (1, N'MAISON', 'USD', 150.00, 8.00, 18.00, 30);
GO

CREATE TABLE dbo.PromoCodes (
    id     INT IDENTITY(1,1) CONSTRAINT PK_PromoCodes PRIMARY KEY,
    code            NVARCHAR(30)  NOT NULL CONSTRAINT UQ_PromoCodes_Code UNIQUE,
    description     NVARCHAR(160) NOT NULL CONSTRAINT DF_PromoCodes_Description DEFAULT N'',
    kind            NVARCHAR(10)  NOT NULL CONSTRAINT CK_PromoCodes_Kind CHECK (kind IN (N'percent', N'fixed')),
    value           DECIMAL(10,2) NOT NULL,
    min_subtotal     DECIMAL(10,2) NOT NULL CONSTRAINT DF_PromoCodes_Min DEFAULT 0 CONSTRAINT CK_PromoCodes_Min CHECK (min_subtotal >= 0),
    starts_on        DATE          NULL,
    ends_on          DATE          NULL,
    max_uses         INT           NULL CONSTRAINT CK_PromoCodes_MaxUses CHECK (max_uses IS NULL OR max_uses >= 1),
    once_per_customer BIT           NOT NULL CONSTRAINT DF_PromoCodes_Once DEFAULT 0,
    is_active        BIT           NOT NULL CONSTRAINT DF_PromoCodes_Active DEFAULT 1,
    created_at       DATETIME2(0)  NOT NULL CONSTRAINT DF_PromoCodes_Created DEFAULT SYSUTCDATETIME(),
    CONSTRAINT CK_PromoCodes_Value CHECK ((kind = N'percent' AND value > 0 AND value <= 100) OR (kind = N'fixed' AND value > 0)),
    CONSTRAINT CK_PromoCodes_Dates CHECK (starts_on IS NULL OR ends_on IS NULL OR ends_on >= starts_on)
);
GO
CREATE TABLE dbo.Orders (
    id       INT IDENTITY(1,1) CONSTRAINT PK_Orders PRIMARY KEY,
    order_number   NVARCHAR(16)  NOT NULL CONSTRAINT UQ_Orders_Number UNIQUE,
    user_id        INT           NULL CONSTRAINT FK_Orders_Users REFERENCES dbo.Users(id) ON DELETE SET NULL,
    email         NVARCHAR(254) NOT NULL,
    status        NVARCHAR(12)  NOT NULL CONSTRAINT DF_Orders_Status DEFAULT N'pending'
                                CONSTRAINT CK_Orders_Status CHECK (status IN (N'pending', N'processing', N'shipped', N'delivered', N'cancelled')),
    delivery      NVARCHAR(10)  NOT NULL CONSTRAINT CK_Orders_Delivery CHECK (delivery IN (N'standard', N'express')),
    shipping      DECIMAL(10,2) NOT NULL CONSTRAINT CK_Orders_Shipping CHECK (shipping >= 0),
    promo_code     NVARCHAR(30)  NULL CONSTRAINT FK_Orders_PromoCodes REFERENCES dbo.PromoCodes(code),
    discount      DECIMAL(10,2) NOT NULL CONSTRAINT DF_Orders_Discount DEFAULT 0
                                CONSTRAINT CK_Orders_Discount CHECK (discount >= 0),
    currency      CHAR(3)       NOT NULL CONSTRAINT DF_Orders_Currency DEFAULT 'USD',
    ship_first_name NVARCHAR(80)  NOT NULL,
    ship_last_name  NVARCHAR(80)  NOT NULL,
    ship_phone     NVARCHAR(40)  NOT NULL CONSTRAINT DF_Orders_ShipPhone DEFAULT N'',
    ship_address   NVARCHAR(300) NOT NULL,
    ship_city      NVARCHAR(120) NOT NULL,
    ship_postcode  NVARCHAR(20)  NOT NULL,
    ship_country   NVARCHAR(80)  NOT NULL,
    placed_at      DATETIME2(3)  NOT NULL CONSTRAINT DF_Orders_Placed DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_Orders_User  ON dbo.Orders(user_id, placed_at DESC);
CREATE INDEX IX_Orders_Email ON dbo.Orders(email) WHERE user_id IS NULL;
CREATE INDEX IX_Orders_Placed ON dbo.Orders(placed_at DESC) INCLUDE (status, user_id, shipping, discount);
CREATE INDEX IX_Orders_Status ON dbo.Orders(status, placed_at DESC);
CREATE INDEX IX_Orders_Promo ON dbo.Orders(promo_code) WHERE promo_code IS NOT NULL;

CREATE TABLE dbo.OrderItems (
    id   INT IDENTITY(1,1) CONSTRAINT PK_OrderItems PRIMARY KEY,
    order_id       INT           NOT NULL CONSTRAINT FK_OrderItems_Orders REFERENCES dbo.Orders(id) ON DELETE CASCADE,
    product_id     INT           NULL CONSTRAINT FK_OrderItems_Products REFERENCES dbo.Products(id),
    variant_id     INT           NULL CONSTRAINT FK_OrderItems_Variants REFERENCES dbo.ProductVariants(id),
    product_name   NVARCHAR(160) NOT NULL,
    colour        NVARCHAR(60)  NOT NULL,
    size          NVARCHAR(20)  NOT NULL,
    sku           NVARCHAR(40)  NOT NULL,
    image_url      NVARCHAR(400) NOT NULL CONSTRAINT DF_OrderItems_Image DEFAULT N'',
    image_fit_to_box BIT         NOT NULL CONSTRAINT DF_OrderItems_ImageFit DEFAULT 0,
    quantity      INT           NOT NULL CONSTRAINT CK_OrderItems_Quantity CHECK (quantity BETWEEN 1 AND 10),
    unit_price     DECIMAL(10,2) NOT NULL,
    line_total     AS CAST(quantity * unit_price AS DECIMAL(10,2)),
    sort_order     INT           NOT NULL CONSTRAINT DF_OrderItems_Sort DEFAULT 0
);
CREATE INDEX IX_OrderItems_Order ON dbo.OrderItems(order_id, sort_order) INCLUDE (quantity, unit_price);
CREATE INDEX IX_OrderItems_Product ON dbo.OrderItems(product_id) INCLUDE (quantity, unit_price);
GO

CREATE TABLE dbo.OrderStatusHistory (
    id       INT IDENTITY(1,1) CONSTRAINT PK_OrderStatusHistory PRIMARY KEY,
    order_id         INT           NOT NULL CONSTRAINT FK_OrderStatusHistory_Orders REFERENCES dbo.Orders(id) ON DELETE CASCADE,
    status          NVARCHAR(12)  NOT NULL CONSTRAINT CK_OrderStatusHistory_Status CHECK (status IN (N'pending', N'processing', N'shipped', N'delivered', N'cancelled')),
    note            NVARCHAR(300) NOT NULL CONSTRAINT DF_OrderStatusHistory_Note DEFAULT N'',
    changed_by_user_id INT           NULL,
    changed_by_name   NVARCHAR(170) NOT NULL CONSTRAINT DF_OrderStatusHistory_By DEFAULT N'',
    changed_at       DATETIME2(3)  NOT NULL CONSTRAINT DF_OrderStatusHistory_At DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_OrderStatusHistory_Order ON dbo.OrderStatusHistory(order_id, id) INCLUDE (status, changed_at);
GO

CREATE TABLE dbo.ContactForms (
    id INT IDENTITY(1,1) CONSTRAINT PK_ContactForms PRIMARY KEY,
    user_id        INT            NULL CONSTRAINT FK_ContactForms_Users REFERENCES dbo.Users(id) ON DELETE SET NULL,
    name          NVARCHAR(120)  NOT NULL,
    email         NVARCHAR(254)  NOT NULL,
    subject       NVARCHAR(160)  NOT NULL,
    message       NVARCHAR(4000) NOT NULL,
    status        NVARCHAR(10)   NOT NULL CONSTRAINT DF_ContactForms_Status DEFAULT N'open'
                                 CONSTRAINT CK_ContactForms_Status CHECK (status IN (N'open', N'answered', N'closed')),
    created_at     DATETIME2(3)   NOT NULL CONSTRAINT DF_ContactForms_Created DEFAULT SYSUTCDATETIME(),
    updated_at     DATETIME2(3)   NOT NULL CONSTRAINT DF_ContactForms_Updated DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_ContactForms_Status ON dbo.ContactForms(status, created_at DESC);
CREATE INDEX IX_ContactForms_User ON dbo.ContactForms(user_id) WHERE user_id IS NOT NULL;
CREATE INDEX IX_ContactForms_Email ON dbo.ContactForms(email, created_at);

CREATE TABLE dbo.ContactFormReplies (
    id       INT IDENTITY(1,1) CONSTRAINT PK_ContactFormReplies PRIMARY KEY,
    contact_form_id INT            NOT NULL CONSTRAINT FK_ContactFormReplies_Forms REFERENCES dbo.ContactForms(id) ON DELETE CASCADE,
    author_user_id  INT            NULL,
    author_name    NVARCHAR(170)  NOT NULL CONSTRAINT DF_ContactFormReplies_Name DEFAULT N'',
    is_staff       BIT            NOT NULL,
    message       NVARCHAR(4000) NOT NULL,
    created_at     DATETIME2(3)   NOT NULL CONSTRAINT DF_ContactFormReplies_Created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_ContactFormReplies_Form ON dbo.ContactFormReplies(contact_form_id, id) INCLUDE (created_at, is_staff);

CREATE TABLE dbo.Notifications (
    id INT IDENTITY(1,1) CONSTRAINT PK_Notifications PRIMARY KEY,
    user_id         INT            NOT NULL CONSTRAINT FK_Notifications_Users REFERENCES dbo.Users(id) ON DELETE CASCADE,
    type           NVARCHAR(20)   NOT NULL CONSTRAINT CK_Notifications_Type
                                  CHECK (type IN (N'ticket_reply', N'order_status', N'collection_drop')),
    title          NVARCHAR(160)  NOT NULL,
    body           NVARCHAR(600)  NOT NULL CONSTRAINT DF_Notifications_Body DEFAULT N'',
    link_url        NVARCHAR(300)  NOT NULL CONSTRAINT DF_Notifications_Link DEFAULT N'',
    is_read         BIT            NOT NULL CONSTRAINT DF_Notifications_Read DEFAULT 0,
    created_at      DATETIME2(3)   NOT NULL CONSTRAINT DF_Notifications_Created DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_Notifications_User ON dbo.Notifications(user_id, id DESC) INCLUDE (is_read, type);
GO

CREATE INDEX IX_ProductImages_Picture   ON dbo.ProductImages(picture_id);
CREATE INDEX IX_ColourImages_Picture    ON dbo.ColourImages(picture_id);
CREATE INDEX IX_Collections_HeroPicture ON dbo.Collections(hero_picture_id);
CREATE INDEX IX_ProductReviews_User     ON dbo.ProductReviews(user_id) WHERE user_id IS NOT NULL;
CREATE INDEX IX_WishlistItems_Product   ON dbo.WishlistItems(product_id);
CREATE INDEX IX_CartItems_Variant       ON dbo.CartItems(variant_id);
CREATE INDEX IX_OrderItems_Variant      ON dbo.OrderItems(variant_id) WHERE variant_id IS NOT NULL;
GO

CREATE TABLE dbo.InfoPages (
    page_key          NVARCHAR(40)  NOT NULL CONSTRAINT PK_InfoPages PRIMARY KEY,
    eyebrow       NVARCHAR(80)  NOT NULL CONSTRAINT DF_InfoPages_Eyebrow DEFAULT N'',
    title         NVARCHAR(160) NOT NULL,
    intro         NVARCHAR(600) NOT NULL CONSTRAINT DF_InfoPages_Intro DEFAULT N'',
    is_accordion   BIT           NOT NULL CONSTRAINT DF_InfoPages_Accordion DEFAULT 0,
    updated_label  NVARCHAR(40)  NOT NULL CONSTRAINT DF_InfoPages_UpdatedLabel DEFAULT N'',
    updated_at     DATETIME2(0)  NOT NULL CONSTRAINT DF_InfoPages_Updated DEFAULT SYSUTCDATETIME()
);

CREATE TABLE dbo.InfoPageSections (
    page_key          NVARCHAR(40)  NOT NULL CONSTRAINT FK_InfoPageSections_Pages REFERENCES dbo.InfoPages(page_key) ON DELETE CASCADE,
    section_order  INT           NOT NULL,
    heading       NVARCHAR(160) NOT NULL,
    CONSTRAINT PK_InfoPageSections PRIMARY KEY (page_key, section_order)
);

CREATE TABLE dbo.InfoPageLines (
    page_key          NVARCHAR(40)   NOT NULL,
    section_order  INT            NOT NULL,
    kind          NVARCHAR(10)   NOT NULL CONSTRAINT CK_InfoPageLines_Kind CHECK (kind IN (N'paragraph', N'point')),
    line_order     INT            NOT NULL,
    text          NVARCHAR(2000) NOT NULL,
    CONSTRAINT PK_InfoPageLines PRIMARY KEY (page_key, section_order, kind, line_order),
    CONSTRAINT FK_InfoPageLines_Sections FOREIGN KEY (page_key, section_order)
        REFERENCES dbo.InfoPageSections(page_key, section_order) ON DELETE CASCADE
);

CREATE TABLE dbo.SizeGuideTables (
    table_key      NVARCHAR(10)  NOT NULL CONSTRAINT PK_SizeGuideTables PRIMARY KEY
                                CONSTRAINT CK_SizeGuideTables_Key CHECK (table_key IN (N'women', N'men', N'denim')),
    title         NVARCHAR(60)  NOT NULL,
    caption       NVARCHAR(120) NOT NULL CONSTRAINT DF_SizeGuideTables_Caption DEFAULT N'',
    sort_order     INT           NOT NULL CONSTRAINT DF_SizeGuideTables_Sort DEFAULT 0,
    updated_at     DATETIME2(0)  NOT NULL CONSTRAINT DF_SizeGuideTables_Updated DEFAULT SYSUTCDATETIME()
);

CREATE TABLE dbo.SizeGuideColumns (
    table_key      NVARCHAR(10)  NOT NULL CONSTRAINT FK_SizeGuideColumns_Tables REFERENCES dbo.SizeGuideTables(table_key) ON DELETE CASCADE,
    column_order   INT           NOT NULL,
    header        NVARCHAR(40)  NOT NULL,
    CONSTRAINT PK_SizeGuideColumns PRIMARY KEY (table_key, column_order)
);

CREATE TABLE dbo.SizeGuideCells (
    table_key      NVARCHAR(10)  NOT NULL,
    row_order      INT           NOT NULL,
    column_order   INT           NOT NULL,
    value         NVARCHAR(40)  NOT NULL CONSTRAINT DF_SizeGuideCells_Value DEFAULT N'',
    CONSTRAINT PK_SizeGuideCells PRIMARY KEY (table_key, row_order, column_order),
    CONSTRAINT FK_SizeGuideCells_Columns FOREIGN KEY (table_key, column_order)
        REFERENCES dbo.SizeGuideColumns(table_key, column_order) ON DELETE CASCADE
);

CREATE TABLE dbo.HomeBanners (
    placement     NVARCHAR(10)  NOT NULL CONSTRAINT PK_HomeBanners PRIMARY KEY
                                CONSTRAINT CK_HomeBanners_Placement CHECK (placement IN (N'hero', N'feature')),
    is_active     BIT           NOT NULL CONSTRAINT DF_HomeBanners_Active DEFAULT 1,
    collection_id INT           NULL CONSTRAINT FK_HomeBanners_Collections REFERENCES dbo.Collections(id) ON DELETE SET NULL,
    updated_at    DATETIME2(0)  NOT NULL CONSTRAINT DF_HomeBanners_Updated DEFAULT SYSUTCDATETIME()
);
GO
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'about', N'Our story', N'Clothes made to be kept', N'{store_name} started with a simple idea: fewer, better pieces that you reach for every week, season after season.', 0, N'');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'about', 0, N'How we design');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 0, N'paragraph', 0, N'Each collection starts with fabric. We choose wool, cotton and leather for how they wear in, then cut shapes that work together, so a new piece fits with what you already own.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 0, N'paragraph', 1, N'We release small collections a few times a year rather than a constant stream of new stock.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'about', 1, N'What we care about');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 1, N'point', 0, N'Natural and recycled fibres wherever they perform well.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 1, N'point', 1, N'Honest pricing, with sales kept to the end of each season.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 1, N'point', 2, N'Repairs and care advice so pieces last longer.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'about', 2, N'Get in touch');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'about', 2, N'paragraph', 0, N'Questions, feedback or a styling request? Write to us at {support_email} or use the contact form.');
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'delivery-returns', N'Help', N'Delivery & returns', N'Free standard delivery on orders over {free_shipping_from}, and {returns_days} days to return anything that isn''t right.', 0, N'');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'delivery-returns', 0, N'Delivery options');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 0, N'point', 0, N'Standard delivery: 3 to 5 working days, {standard_delivery}, free over {free_shipping_from}.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 0, N'point', 1, N'Express delivery: 1 to 2 working days, {express_delivery}.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 0, N'point', 2, N'Orders placed before 1 pm on a working day leave the same day.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'delivery-returns', 1, N'Returns');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 1, N'paragraph', 0, N'You have {returns_days} days from delivery to return unworn items with their tags attached. Refunds go back to the original payment method within 5 working days of the return arriving.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 1, N'paragraph', 1, N'Items marked final sale cannot be returned.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'delivery-returns', 2, N'Cancelling an order');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 2, N'paragraph', 0, N'While an order is still waiting to be prepared, you can cancel it yourself from Orders in your account. Once we start preparing it, contact us and we''ll do our best.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'delivery-returns', 3, N'Exchanges');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'delivery-returns', 3, N'paragraph', 0, N'Need another size? Start a return and place a new order, so the size you want is held for you straight away.');
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'faq', N'Help', N'Frequently asked questions', N'Quick answers to the questions we hear most.', 1, N'');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 0, N'How do I find my size?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 0, N'paragraph', 0, N'Each product page links to the size guide. If you are between sizes, the product reviews often say whether a piece runs large or small.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 1, N'When will my order arrive?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 1, N'paragraph', 0, N'Standard delivery takes 3 to 5 working days and express 1 to 2. Orders over {free_shipping_from} ship free with standard delivery.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 2, N'Can I change or cancel my order?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 2, N'paragraph', 0, N'You can cancel an order yourself from Orders in your account while it is waiting to be prepared. After that, contact us and we will do our best.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 3, N'Do you have discount codes?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 3, N'paragraph', 0, N'Sometimes. If you have one, enter it at checkout and the discount shows before you place your order.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 4, N'How do I return something?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 4, N'paragraph', 0, N'You have {returns_days} days from delivery. Items must be unworn with tags attached.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 5, N'Do you ship internationally?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 5, N'paragraph', 0, N'Yes, to most countries in Europe and North America. Delivery times and costs are shown at checkout.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'faq', 6, N'How should I care for wool?');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'faq', 6, N'paragraph', 0, N'Hand wash cold, press out the water in a towel and dry flat. Air knitwear between wears rather than washing often.');
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'privacy', N'Policies', N'Privacy policy', N'This page explains what we keep about you when you shop with us, and why.', 0, N'December 2026');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'privacy', 0, N'What is stored');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 0, N'point', 0, N'Your account details: name, email, phone and saved addresses.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 0, N'point', 1, N'Your bag, wishlist and orders, so you can pick up where you left off and follow your deliveries.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 0, N'point', 2, N'Messages you send us through the contact form, and our replies.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 0, N'point', 3, N'Reviews you write, with your first name and the first letter of your last name.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 0, N'point', 4, N'No payment card details. We never ask for them on this site.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'privacy', 1, N'How we use it');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 1, N'paragraph', 0, N'Only to run your account, deliver your orders and answer your messages. We send newsletters only if you ask for them.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'privacy', 2, N'Your choices');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'privacy', 2, N'paragraph', 0, N'You can change your details in your account at any time. Contact us to see, correct or delete what we keep about you.');
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'terms', N'Policies', N'Terms of sale', N'These terms apply to every order placed on this site.', 0, N'December 2026');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'terms', 0, N'Prices');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'terms', 0, N'paragraph', 0, N'Prices are shown in the currency at checkout and include any taxes. Delivery charges are shown at checkout before you place an order.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'terms', 1, N'Discount codes');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'terms', 1, N'paragraph', 0, N'One code per order. A code may have dates, a minimum spend or a limit on how often it can be used, and it can''t be exchanged for cash.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'terms', 2, N'Orders');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'terms', 2, N'paragraph', 0, N'An order is confirmed once it appears in your account with its order number. We may cancel an order if an item turns out to be unavailable, and would refund you in full.');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'terms', 3, N'Returns');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'terms', 3, N'paragraph', 0, N'See Delivery & returns for the {returns_days}-day returns policy.');
INSERT dbo.InfoPages (page_key, eyebrow, title, intro, is_accordion, updated_label) VALUES (N'size-guide', N'Help', N'Size guide', N'All measurements are body measurements in centimetres. If you are between sizes, go up for a relaxed fit and down for a closer one.', 0, N'');
INSERT dbo.InfoPageSections (page_key, section_order, heading) VALUES (N'size-guide', 0, N'How to measure');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'size-guide', 0, N'point', 0, N'Bust or chest: around the fullest part, keeping the tape level.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'size-guide', 0, N'point', 1, N'Waist: around the narrowest part of your natural waist.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'size-guide', 0, N'point', 2, N'Hip: around the fullest part of your hips, feet together.');
INSERT dbo.InfoPageLines (page_key, section_order, kind, line_order, text) VALUES (N'size-guide', 0, N'point', 3, N'Inside leg: from the top of your inner thigh to the floor.');
INSERT dbo.SizeGuideTables (table_key, title, caption, sort_order) VALUES (N'women', N'Women', N'Women''s sizes', 0);
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 0, N'Size');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 1, N'UK');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 2, N'EU');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 3, N'US');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 4, N'Bust (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 5, N'Waist (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'women', 6, N'Hip (cm)');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 0, N'XS');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 1, N'6');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 2, N'34');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 3, N'2');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 4, N'80');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 5, N'62');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 0, 6, N'88');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 0, N'S');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 1, N'8');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 2, N'36');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 3, N'4');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 4, N'84');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 5, N'66');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 1, 6, N'92');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 0, N'M');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 1, N'10');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 2, N'38');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 3, N'6');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 4, N'88');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 5, N'70');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 2, 6, N'96');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 0, N'L');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 1, N'12');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 2, N'40');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 3, N'8');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 4, N'94');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 5, N'76');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 3, 6, N'102');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 0, N'XL');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 1, N'14');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 2, N'42');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 3, N'10');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 4, N'100');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 5, N'82');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'women', 4, 6, N'108');
INSERT dbo.SizeGuideTables (table_key, title, caption, sort_order) VALUES (N'men', N'Men', N'Men''s sizes', 1);
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'men', 0, N'Size');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'men', 1, N'Chest (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'men', 2, N'Waist (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'men', 3, N'Sleeve (cm)');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 0, 0, N'XS');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 0, 1, N'86');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 0, 2, N'72');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 0, 3, N'61');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 1, 0, N'S');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 1, 1, N'92');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 1, 2, N'78');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 1, 3, N'62');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 2, 0, N'M');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 2, 1, N'98');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 2, 2, N'84');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 2, 3, N'63');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 3, 0, N'L');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 3, 1, N'104');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 3, 2, N'90');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 3, 3, N'64');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 4, 0, N'XL');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 4, 1, N'110');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 4, 2, N'96');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'men', 4, 3, N'65');
INSERT dbo.SizeGuideTables (table_key, title, caption, sort_order) VALUES (N'denim', N'Denim', N'Denim waist sizes', 2);
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'denim', 0, N'Waist size');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'denim', 1, N'Waist (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'denim', 2, N'Hip (cm)');
INSERT dbo.SizeGuideColumns (table_key, column_order, header) VALUES (N'denim', 3, N'Inside leg (cm)');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 0, 0, N'26');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 0, 1, N'66');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 0, 2, N'92');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 0, 3, N'78');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 1, 0, N'28');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 1, 1, N'71');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 1, 2, N'97');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 1, 3, N'78');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 2, 0, N'30');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 2, 1, N'76');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 2, 2, N'102');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 2, 3, N'79');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 3, 0, N'32');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 3, 1, N'81');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 3, 2, N'107');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 3, 3, N'79');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 4, 0, N'34');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 4, 1, N'86');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 4, 2, N'112');
INSERT dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (N'denim', 4, 3, N'80');
INSERT dbo.HomeBanners (placement, is_active) VALUES (N'hero', 1), (N'feature', 1);
GO

CREATE VIEW dbo.ProductRatings AS
SELECT p.id AS product_id,
       CAST(COALESCE(ROUND(AVG(CAST(r.rating AS DECIMAL(4,2))), 1), 0) AS DECIMAL(2,1)) AS rating,
       COUNT(r.id) AS review_count
FROM dbo.Products p
LEFT JOIN dbo.ProductReviews r ON r.product_id = p.id AND r.status = N'approved'
GROUP BY p.id;
GO

CREATE VIEW dbo.PromoCodeUses AS
SELECT c.id AS promo_code_id, COUNT(o.id) AS used_count, CAST(COALESCE(SUM(o.discount), 0) AS DECIMAL(12,2)) AS discount_given
FROM dbo.PromoCodes c
LEFT JOIN dbo.Orders o ON o.promo_code = c.code AND o.status <> N'cancelled'
GROUP BY c.id;
GO

CREATE VIEW dbo.OrdersWithTotals AS
SELECT o.id, o.order_number, o.user_id, o.email, o.status, o.delivery, o.shipping, o.promo_code, o.discount,
       o.currency, o.ship_first_name, o.ship_last_name, o.ship_phone, o.ship_address, o.ship_city, o.ship_postcode,
       o.ship_country, o.placed_at,
       CAST(COALESCE(i.subtotal, 0) AS DECIMAL(10,2)) AS subtotal,
       CAST(COALESCE(i.subtotal, 0) - o.discount + o.shipping AS DECIMAL(10,2)) AS total,
       COALESCE(h.changed_at, o.placed_at) AS status_changed_at
FROM dbo.Orders o
OUTER APPLY (SELECT SUM(l.quantity * l.unit_price) AS subtotal FROM dbo.OrderItems l WHERE l.order_id = o.id) i
OUTER APPLY (SELECT MAX(x.changed_at) AS changed_at FROM dbo.OrderStatusHistory x WHERE x.order_id = o.id) h;
GO

CREATE VIEW dbo.ContactFormActivity AS
SELECT f.id AS contact_form_id, COALESCE(r.last_reply_at, f.created_at) AS last_message_at
FROM dbo.ContactForms f
OUTER APPLY (SELECT MAX(x.created_at) AS last_reply_at FROM dbo.ContactFormReplies x WHERE x.contact_form_id = f.id) r;
GO


USE MaisonShop;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;

DELETE FROM dbo.CollectionProducts; DELETE FROM dbo.CollectionStory; DELETE FROM dbo.Collections;
DELETE FROM dbo.ProductReviews; DELETE FROM dbo.ProductDetails; DELETE FROM dbo.ColourImages; DELETE FROM dbo.ProductImages;
DELETE FROM dbo.ProductVariants; DELETE FROM dbo.ProductColours; DELETE FROM dbo.ProductSizes;
DELETE FROM dbo.Products; DELETE FROM dbo.Categories;
DELETE FROM dbo.Pictures;

SET IDENTITY_INSERT dbo.Categories ON;
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (1, N'Knitwear', N'Cable, rib and fine-gauge knits for cool mornings.', 0);
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (2, N'Tops & Shirts', N'Clean tees, crisp poplin and easy layers.', 1);
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (3, N'Dresses', N'Fluid shapes that move with you.', 2);
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (4, N'Outerwear', N'Coats and jackets cut to last more than a season.', 3);
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (5, N'Denim', N'Rigid cotton denim in straight, honest cuts.', 4);
INSERT dbo.Categories (id, name, blurb, sort_order) VALUES (6, N'Accessories', N'Leather pieces to finish the look.', 5);
SET IDENTITY_INSERT dbo.Categories OFF;

IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-1.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-1.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-2.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-3.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-3.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-4.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-4.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-5.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-5.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-6.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-6.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-7.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-7.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-8.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-8.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-9.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-9.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-10.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-10.jpg', 704, 956);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-large-item3.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-large-item3.jpg', 627, 814);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item3.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item3.jpg', 460, 495);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item3.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item3.jpg', 627, 465);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item1.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item1.jpg', 627, 814);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/cat-item1.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/cat-item1.jpg', 460, 495);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item2.jpg', 627, 814);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item2.jpg', 460, 495);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-1.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-1.jpg', 688, 860);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-2.jpg', 688, 860);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-5.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-5.jpg', 688, 860);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-6.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-6.jpg', 688, 860);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/single-image-2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/single-image-2.jpg', 1404, 1372);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item2.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item2.jpg', 628, 465);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/insta-item1.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/insta-item1.jpg', 400, 400);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-4.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-4.jpg', 688, 860);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/hero-quiet-season.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/hero-quiet-season.jpg', 1920, 841);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-soft-tailoring.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-soft-tailoring.jpg', 1100, 1075);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-city-layers.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-city-layers.jpg', 1600, 748);
IF NOT EXISTS (SELECT 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-golden-hour.jpg') INSERT dbo.Pictures (url, width, height) VALUES (N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-golden-hour.jpg', 1240, 883);

SET IDENTITY_INSERT dbo.Products ON;
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (1, N'Cable Knit Vest', 1, N'women', 89, NULL, NULL, N'A sleeveless V-neck vest in a chunky cable stitch. Layer it over shirts now and on its own when it warms up.', N'Hand wash cold and dry flat.', 1);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (2, N'Ribbed Tank & Wide Trousers', 2, N'women', 120, NULL, NULL, N'A matching set: a close-fitting ribbed tank and high-waisted trousers with a soft, wide leg.', N'Machine wash at 30°C. Cool iron.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (3, N'Cropped Sports Top', 2, N'women', 38, NULL, NULL, N'A supportive cropped top in a smooth, quick-drying stretch fabric.', N'Machine wash cold. Do not tumble dry.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (4, N'Classic White Tee', 2, N'unisex', 32, NULL, NULL, N'A heavyweight cotton T-shirt with a clean crew neck that keeps its shape wash after wash.', N'Machine wash at 30°C inside out.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (5, N'Floral Midi Dress', 3, N'women', 135, NULL, NULL, N'A floaty midi dress in a small floral print, with a fitted waist and a soft flared skirt.', N'Hand wash or dry clean.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (6, N'Tailored Black Blazer', 4, N'women', 250, N'price', 51, N'A single-breasted blazer with soft shoulders and a nipped waist. Wear it with denim or the matching trousers.', N'Dry clean only.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (7, N'Straight Light Jeans', 5, N'women', 95, NULL, NULL, N'High-rise jeans with a straight leg in rigid cotton denim that softens with wear.', N'Wash rarely, cold and inside out.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (8, N'White Poplin Shirt', 2, N'women', 72, NULL, NULL, N'An oversized shirt in crisp cotton poplin with a dropped shoulder and a long back hem.', N'Machine wash at 40°C. Iron while damp.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (9, N'Cream Overshirt', 4, N'men', 110, NULL, NULL, N'A heavy cotton twill overshirt that works as a light jacket, with two chest pockets.', N'Machine wash at 30°C.', 1);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (10, N'Green Turtleneck Sweater', 1, N'men', 115, NULL, NULL, N'A fine merino roll-neck that is warm without bulk. Tuck it in or wear it loose.', N'Hand wash cold and dry flat.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (11, N'Leather Bucket Bag', 6, N'women', 185, NULL, NULL, N'A structured bucket bag in vegetable-tanned leather, with a drawstring top and adjustable strap.', N'Wipe clean. Store in the dust bag.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (12, N'Black Ringer Tee', 2, N'men', 36, NULL, NULL, N'A soft jersey tee with contrast ribbing at the neck and sleeves.', N'Machine wash at 30°C.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (13, N'Scoop Neck Knit Top', 1, N'women', 68, NULL, NULL, N'A fine-gauge knit with a low scoop neck and long, slim sleeves.', N'Machine wash on a wool cycle.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (14, N'Oversized Trench Coat', 4, N'women', 260, NULL, NULL, N'A long double-breasted trench in water-resistant cotton gabardine, with a removable belt.', N'Dry clean only.', 1);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (15, N'Check Wool Blazer', 4, N'women', 230, N'price', 41, N'A relaxed single-breasted blazer in a brushed wool check.', N'Dry clean only.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (16, N'Camel Cape Coat', 4, N'women', 300, N'percentage', 20, N'A wool-blend cape coat with arm slits and a soft, enveloping drape.', N'Dry clean only.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (17, N'Cropped Brown Shirt', 2, N'women', 64, NULL, NULL, N'A boxy cropped shirt in a soft washed cotton that pairs well with high-waisted trousers.', N'Machine wash at 30°C.', 0);
INSERT dbo.Products (id, name, category_id, gender, price, discount_type, discount_amount, description, care, is_new) VALUES (18, N'Shearling Collar Jacket', 4, N'men', 230, NULL, NULL, N'A suede-finish jacket with a warm shearling-style collar and a cosy quilted lining.', N'Specialist clean only.', 0);
SET IDENTITY_INSERT dbo.Products OFF;

SET IDENTITY_INSERT dbo.ProductColours ON;
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (1, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (1, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (1, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (1, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (1, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (1, 1, N'Oat', '#d9cbb3', 1, NULL, 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (2, 1, N'Charcoal', '#4a4846', 0, NULL, 1);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (3, 1, N'Ecru', '#efe8da', 0, NULL, 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (2, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (2, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (2, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (2, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (2, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (4, 2, N'Bone', '#ece6da', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (3, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (3, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (3, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (3, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (3, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (5, 3, N'Black', '#1b1b1b', 1, NULL, 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (6, 3, N'Sage', '#a3ad97', 0, NULL, 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (4, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (4, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (4, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (4, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (4, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (7, 4, N'White', '#fbfbf8', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (5, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (5, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (5, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (5, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (5, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (8, 5, N'Garden print', '#7d8b63', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (6, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (6, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (6, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (6, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (6, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (9, 6, N'Black', '#161616', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (7, N'26', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (7, N'28', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (7, N'30', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (7, N'32', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (7, N'34', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (10, 7, N'Light wash', '#a9bfd3', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (8, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (8, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (8, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (8, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (8, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (11, 8, N'White', '#f8f7f3', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (9, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (9, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (9, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (9, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (9, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (12, 9, N'Cream', '#e9e1cf', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (10, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (10, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (10, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (10, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (10, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (13, 10, N'Moss', '#56604a', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (11, N'One size', 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (14, 11, N'Tan', '#a26f45', 1, NULL, 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (15, 11, N'Black', '#1a1a1a', 0, NULL, 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (12, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (12, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (12, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (12, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (12, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (16, 12, N'Black', '#1a1a1a', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (13, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (13, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (13, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (13, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (13, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (17, 13, N'Stone', '#cfc6b8', 1, NULL, 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (18, 13, N'Black', '#1c1c1c', 0, NULL, 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (14, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (14, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (14, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (14, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (14, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (19, 14, N'Sand', '#c8b08a', 1, NULL, 0);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (20, 14, N'Black', '#1d1d1d', 0, 275, 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (15, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (15, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (15, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (15, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (15, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (21, 15, N'Brown check', '#7a5a43', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (16, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (16, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (16, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (16, N'L', 3);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (22, 16, N'Camel', '#b88a5a', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (17, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (17, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (17, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (17, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (17, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (23, 17, N'Chocolate', '#5b3a29', 1, NULL, 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (18, N'XS', 0);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (18, N'S', 1);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (18, N'M', 2);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (18, N'L', 3);
INSERT dbo.ProductSizes (product_id, size, sort_order) VALUES (18, N'XL', 4);
INSERT dbo.ProductColours (id, product_id, name, hex, is_main, price_override, sort_order) VALUES (24, 18, N'Tobacco', '#6b4a32', 1, NULL, 0);
SET IDENTITY_INSERT dbo.ProductColours OFF;

INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (1, N'XS', N'MS-001-OAT-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (1, N'S', N'MS-001-OAT-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (1, N'M', N'MS-001-OAT-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (1, N'L', N'MS-001-OAT-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (1, N'XL', N'MS-001-OAT-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (2, N'XS', N'MS-001-CHARCO-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (2, N'S', N'MS-001-CHARCO-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (2, N'M', N'MS-001-CHARCO-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (2, N'L', N'MS-001-CHARCO-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (2, N'XL', N'MS-001-CHARCO-XL', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (3, N'XS', N'MS-001-ECRU-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (3, N'S', N'MS-001-ECRU-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (3, N'M', N'MS-001-ECRU-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (3, N'L', N'MS-001-ECRU-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (3, N'XL', N'MS-001-ECRU-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (4, N'XS', N'MS-002-BONE-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (4, N'S', N'MS-002-BONE-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (4, N'M', N'MS-002-BONE-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (4, N'L', N'MS-002-BONE-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (4, N'XL', N'MS-002-BONE-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (5, N'XS', N'MS-003-BLACK-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (5, N'S', N'MS-003-BLACK-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (5, N'M', N'MS-003-BLACK-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (5, N'L', N'MS-003-BLACK-L', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (5, N'XL', N'MS-003-BLACK-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (6, N'XS', N'MS-003-SAGE-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (6, N'S', N'MS-003-SAGE-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (6, N'M', N'MS-003-SAGE-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (6, N'L', N'MS-003-SAGE-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (6, N'XL', N'MS-003-SAGE-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (7, N'XS', N'MS-004-WHITE-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (7, N'S', N'MS-004-WHITE-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (7, N'M', N'MS-004-WHITE-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (7, N'L', N'MS-004-WHITE-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (7, N'XL', N'MS-004-WHITE-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (8, N'XS', N'MS-005-GARDEN-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (8, N'S', N'MS-005-GARDEN-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (8, N'M', N'MS-005-GARDEN-M', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (8, N'L', N'MS-005-GARDEN-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (8, N'XL', N'MS-005-GARDEN-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (9, N'XS', N'MS-006-BLACK-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (9, N'S', N'MS-006-BLACK-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (9, N'M', N'MS-006-BLACK-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (9, N'L', N'MS-006-BLACK-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (9, N'XL', N'MS-006-BLACK-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (10, N'26', N'MS-007-LIGHTW-26', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (10, N'28', N'MS-007-LIGHTW-28', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (10, N'30', N'MS-007-LIGHTW-30', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (10, N'32', N'MS-007-LIGHTW-32', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (10, N'34', N'MS-007-LIGHTW-34', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (11, N'XS', N'MS-008-WHITE-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (11, N'S', N'MS-008-WHITE-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (11, N'M', N'MS-008-WHITE-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (11, N'L', N'MS-008-WHITE-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (11, N'XL', N'MS-008-WHITE-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (12, N'XS', N'MS-009-CREAM-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (12, N'S', N'MS-009-CREAM-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (12, N'M', N'MS-009-CREAM-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (12, N'L', N'MS-009-CREAM-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (12, N'XL', N'MS-009-CREAM-XL', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (13, N'XS', N'MS-010-MOSS-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (13, N'S', N'MS-010-MOSS-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (13, N'M', N'MS-010-MOSS-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (13, N'L', N'MS-010-MOSS-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (13, N'XL', N'MS-010-MOSS-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (14, N'One size', N'MS-011-TAN-ONESIZ', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (15, N'One size', N'MS-011-BLACK-ONESIZ', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (16, N'XS', N'MS-012-BLACK-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (16, N'S', N'MS-012-BLACK-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (16, N'M', N'MS-012-BLACK-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (16, N'L', N'MS-012-BLACK-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (16, N'XL', N'MS-012-BLACK-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (17, N'XS', N'MS-013-STONE-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (17, N'S', N'MS-013-STONE-S', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (17, N'M', N'MS-013-STONE-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (17, N'L', N'MS-013-STONE-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (17, N'XL', N'MS-013-STONE-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (18, N'XS', N'MS-013-BLACK-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (18, N'S', N'MS-013-BLACK-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (18, N'M', N'MS-013-BLACK-M', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (18, N'L', N'MS-013-BLACK-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (18, N'XL', N'MS-013-BLACK-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (19, N'XS', N'MS-014-SAND-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (19, N'S', N'MS-014-SAND-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (19, N'M', N'MS-014-SAND-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (19, N'L', N'MS-014-SAND-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (19, N'XL', N'MS-014-SAND-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (20, N'XS', N'MS-014-BLACK-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (20, N'S', N'MS-014-BLACK-S', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (20, N'M', N'MS-014-BLACK-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (20, N'L', N'MS-014-BLACK-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (20, N'XL', N'MS-014-BLACK-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (21, N'XS', N'MS-015-BROWNC-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (21, N'S', N'MS-015-BROWNC-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (21, N'M', N'MS-015-BROWNC-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (21, N'L', N'MS-015-BROWNC-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (21, N'XL', N'MS-015-BROWNC-XL', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (22, N'XS', N'MS-016-CAMEL-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (22, N'S', N'MS-016-CAMEL-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (22, N'M', N'MS-016-CAMEL-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (22, N'L', N'MS-016-CAMEL-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (23, N'XS', N'MS-017-CHOCOL-XS', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (23, N'S', N'MS-017-CHOCOL-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (23, N'M', N'MS-017-CHOCOL-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (23, N'L', N'MS-017-CHOCOL-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (23, N'XL', N'MS-017-CHOCOL-XL', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (24, N'XS', N'MS-018-TOBACC-XS', 0);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (24, N'S', N'MS-018-TOBACC-S', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (24, N'M', N'MS-018-TOBACC-M', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (24, N'L', N'MS-018-TOBACC-L', 25);
INSERT dbo.ProductVariants (colour_id, size, sku, stock) VALUES (24, N'XL', N'MS-018-TOBACC-XL', 25);

INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 1, id, N'Model wearing an oat cable knit vest over a white shirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-1.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (1, 0, N'70% wool, 30% recycled polyamide');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (1, 1, N'Relaxed fit, hits at the hip');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (1, 2, N'Ribbed neckline, armholes and hem');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (1, N'Selin K.', 5, N'Better in person', N'The cable is deep and the wool feels soft, not scratchy. I sized down for a neater fit.', '2026-10-21');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (1, N'Hannah P.', 4, N'Warm and easy', N'Lovely colour. It runs a little roomy around the arms.', '2026-11-02');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 2, id, N'Model in a fitted ribbed tank and high-waisted wide-leg trousers', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-2.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (2, 0, N'Tank: 95% cotton, 5% elastane');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (2, 1, N'Trousers: 100% lyocell');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (2, 2, N'Elasticated back waist');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (2, N'Ayşe D.', 4, N'Comfortable all day', N'The trousers drape beautifully. The tank is quite fitted, so size up if you are between sizes.', '2026-09-14');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 3, id, N'Model wearing a cropped black sports top', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-3.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (3, 0, N'78% recycled polyamide, 22% elastane');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (3, 1, N'Medium support');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (3, 2, N'Removable pads');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (3, N'Mia R.', 4, N'Stays put', N'Good support for yoga and runs. The band is snug at first.', '2026-08-30');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 4, id, N'Model in a plain white crew-neck T-shirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-4.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (4, 0, N'100% organic cotton, 220 gsm');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (4, 1, N'Regular fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (4, 2, N'Pre-shrunk');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (4, N'Deniz A.', 5, N'The one', N'Thick enough that it is not see-through. I bought three.', '2026-07-12');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (4, N'Tom W.', 5, N'Perfect basic', N'True to size and the collar has not stretched.', '2026-10-05');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 5, id, N'Model wearing a floral print midi dress', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-5.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (5, 0, N'100% viscose');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (5, 1, N'Fully lined');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (5, 2, N'Concealed side zip');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (5, N'Elif S.', 5, N'Wedding guest win', N'So many compliments. The lining makes it hang really well.', '2026-06-20');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 6, id, N'Model in a single-breasted black tailored blazer', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613095/maison/product-item-6.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (6, 0, N'64% wool, 34% polyester, 2% elastane');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (6, 1, N'Half lined');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (6, 2, N'Two flap pockets');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (6, N'Zeynep T.', 5, N'Sharp but comfortable', N'Fits like it was made for me. Great value on sale.', '2026-11-18');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 7, id, N'Model wearing light-wash straight-leg jeans', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-7.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (7, 0, N'100% cotton denim, 12 oz');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (7, 1, N'High rise, full length');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (7, 2, N'Five-pocket styling');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (7, N'Lara M.', 4, N'Classic shape', N'Stiff at first, perfect after a week. Take your usual size.', '2026-10-09');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 8, id, N'Model in a crisp white oversized poplin shirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-8.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (8, 0, N'100% cotton poplin');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (8, 1, N'Oversized fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (8, 2, N'Mother-of-pearl buttons');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (8, N'Ece Y.', 5, N'Crisp and cool', N'Looks expensive. It does need ironing.', '2026-09-03');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 9, id, N'Model wearing a cream heavy cotton overshirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/product-item-9.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (9, 0, N'100% cotton twill');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (9, 1, N'Boxy fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (9, 2, N'Corozo buttons');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (9, N'Mert O.', 4, N'Great layer', N'Thick and well made. Slightly short in the sleeve for me.', '2026-11-11');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 10, id, N'Model wearing a moss green turtleneck sweater', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/product-item-10.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (10, 0, N'100% extra-fine merino wool');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (10, 1, N'Regular fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (10, 2, N'Fully fashioned seams');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (10, N'Emre B.', 5, N'Softest knit I own', N'No itch at all. The colour is richer in person.', '2026-10-28');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 11, id, N'Tan leather bucket bag carried on the shoulder', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-large-item3.jpg';
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 11, id, N'Close view of the tan leather bucket bag', 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item3.jpg';
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 11, id, N'Tan leather bucket bag styled with a light outfit', 2 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item3.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (11, 0, N'100% leather, suede lined');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (11, 1, N'H 26 cm × W 22 cm × D 14 cm');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (11, 2, N'Inner zip pocket');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (11, N'Naz G.', 5, N'Ages beautifully', N'The leather is already softening. Fits a lot more than you would think.', '2026-08-19');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 12, id, N'Model wearing a black ringer T-shirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item1.jpg';
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 12, id, N'Close view of the black ringer T-shirt', 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/cat-item1.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (12, 0, N'100% cotton jersey');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (12, 1, N'Regular fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (12, 2, N'Ribbed trims');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (12, N'Can E.', 4, N'Nice weight', N'Good everyday tee. Shrank a touch in the dryer, so air dry it.', '2026-07-27');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 13, id, N'Model wearing a stone-coloured scoop neck knit top', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-large-item2.jpg';
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 13, id, N'Close view of the stone scoop neck knit top', 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613092/maison/cat-item2.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (13, 0, N'55% cotton, 45% modal');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (13, 1, N'Slim fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (13, 2, N'Lightweight knit');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (13, N'Irem L.', 5, N'Elegant basic', N'Looks great with tailored trousers. Slightly sheer in the light.', '2026-09-22');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 14, id, N'Model in a long oversized trench coat', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-1.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (14, 0, N'100% cotton gabardine, water-resistant finish');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (14, 1, N'Oversized fit, mid-calf length');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (14, 2, N'Storm flap and buckled cuffs');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (14, N'Pelin H.', 5, N'Worth it', N'Proper weight and it really does keep the rain off.', '2026-11-25');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 15, id, N'Model wearing a brown check wool blazer', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-2.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (15, 0, N'80% wool, 20% polyamide');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (15, 1, N'Relaxed fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (15, 2, N'Fully lined');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (15, N'Gizem C.', 4, N'Cosy tailoring', N'Warm enough for autumn on its own. Sleeves are long.', '2026-10-15');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 16, id, N'Model in a camel wool cape coat', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-5.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (16, 0, N'70% wool, 30% polyamide');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (16, 1, N'One relaxed silhouette');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (16, 2, N'Hook-and-eye front');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (16, N'Defne U.', 5, N'Statement piece', N'Feels luxurious. Best over a fine knit.', '2026-11-30');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 17, id, N'Model wearing a cropped chocolate brown shirt', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613091/maison/banner-image-6.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (17, 0, N'100% cotton');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (17, 1, N'Cropped boxy fit');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (17, 2, N'Patch pocket');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (17, N'Asya N.', 4, N'Great colour', N'Short on me, so works best with high-rise bottoms.', '2026-08-08');
INSERT dbo.ProductImages (product_id, picture_id, alt, sort_order) SELECT 18, id, N'Model in a jacket with a shearling collar', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613090/maison/banner-image-4.jpg';
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (18, 0, N'Shell: 100% polyester suede finish');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (18, 1, N'Collar: recycled faux shearling');
INSERT dbo.ProductDetails (product_id, sort_order, text) VALUES (18, 2, N'Quilted lining');
INSERT dbo.ProductReviews (product_id, author, rating, title, body, created_at) VALUES (18, N'Kerem Ş.', 5, N'Winter staple', N'Warmer than it looks and the collar is very soft.', '2026-12-01');

INSERT dbo.ColourImages (colour_id, picture_id, alt, fit_to_box, sort_order) SELECT 2, id, N'Model in a charcoal layered knit look', 0, 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613096/maison/single-image-2.jpg';
INSERT dbo.ColourImages (colour_id, picture_id, alt, fit_to_box, sort_order) SELECT 3, id, N'Model in an ecru knit top', 0, 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/cat-sm-item2.jpg';
INSERT dbo.ColourImages (colour_id, picture_id, alt, fit_to_box, sort_order) SELECT 18, id, N'Model wearing a black knit look', 1, 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/insta-item1.jpg';

SET IDENTITY_INSERT dbo.Collections ON;
INSERT dbo.Collections (id, name, kicker, intro, hero_picture_id, hero_alt, sort_order) SELECT 1, N'The Quiet Season', N'Autumn–Winter 2026', N'Soft knits and long coats in oat, moss and camel. Pieces made to be worn on repeat.', id, N'Two models in stone-coloured coats against a clear blue-grey sky', 0 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613094/maison/hero-quiet-season.jpg';
INSERT dbo.Collections (id, name, kicker, intro, hero_picture_id, hero_alt, sort_order) SELECT 2, N'Soft Tailoring', N'The edit', N'Blazers and shirts with a gentler line. Structure where you want it, ease everywhere else.', id, N'Two models in relaxed pinstripe blazers in warm afternoon light', 1 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-soft-tailoring.jpg';
INSERT dbo.Collections (id, name, kicker, intro, hero_picture_id, hero_alt, sort_order) SELECT 3, N'City Layers', N'The edit', N'Clean basics and a few strong outer layers for days that start early and end late.', id, N'Two models in pale grey suits in front of a ribbed metal wall', 2 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-city-layers.jpg';
INSERT dbo.Collections (id, name, kicker, intro, hero_picture_id, hero_alt, sort_order) SELECT 4, N'Golden Hour', N'The edit', N'Warm tones, fluid fabrics and leather that catches the evening light.', id, N'Model in a brown check blazer leaning against a pale wall', 3 FROM dbo.Pictures WHERE url = N'https://res.cloudinary.com/fm4fntam/image/upload/v1797613093/maison/editorial-golden-hour.jpg';
SET IDENTITY_INSERT dbo.Collections OFF;
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (1, 0, N'We started with the coats: long, generous shapes in wool and cotton gabardine that sit easily over everything else.');
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (1, 1, N'Underneath, the knits do the work. A cable vest, a fine merino roll-neck and a heavy overshirt make the layers you reach for every morning.');
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (1, 14, 0);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (1, 16, 1);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (1, 1, 2);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (1, 10, 3);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (1, 9, 4);
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (2, 0, N'Tailoring without the stiffness. Shoulders are soft, linings are light and every piece works with denim as well as trousers.');
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (2, 1, N'Start with the black blazer, then add a crisp poplin shirt or a fine scoop-neck knit.');
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (2, 6, 0);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (2, 15, 1);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (2, 8, 2);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (2, 13, 3);
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (3, 0, N'A good white tee, straight jeans and one coat that does everything. The rest is detail.');
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (3, 1, N'Every piece here is designed to layer with the others, so the edit works as a full wardrobe for the week.');
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 4, 0);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 7, 1);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 12, 2);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 14, 3);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 18, 4);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (3, 6, 5);
INSERT dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (4, 0, N'Made for long evenings: a floral midi, a relaxed matching set and a bag that goes from desk to dinner.');
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (4, 5, 0);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (4, 2, 1);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (4, 17, 2);
INSERT dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (4, 11, 3);

UPDATE v SET stock = 2 FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id
WHERE pc.product_id = 1 AND pc.is_main = 1 AND v.size = N'S' AND v.stock > 0;
UPDATE v SET stock = 1 FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id
WHERE pc.product_id = 6 AND pc.is_main = 1 AND v.size = N'M' AND v.stock > 0;

UPDATE dbo.HomeBanners SET collection_id = CASE placement WHEN N'hero' THEN 1 ELSE 2 END, is_active = 1;

IF NOT EXISTS (SELECT 1 FROM dbo.PromoCodes WHERE code = N'WELCOME10')
    INSERT dbo.PromoCodes (code, description, kind, value, min_subtotal) VALUES (N'WELCOME10', N'10% off orders of 100 or more', N'percent', 10, 100);

COMMIT TRANSACTION;
PRINT N'MaisonShop is ready.';
GO
