-- MySQL schema for this project (generated)
-- Generated: 2026-04-18T23:39:01Z
-- Run this file inside MySQL Workbench.
-- Optional:
--   CREATE DATABASE IF NOT EXISTS multivendor;
--   USE multivendor;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `chat_messages`;
DROP TABLE IF EXISTS `chat_threads`;
DROP TABLE IF EXISTS `complaints`;
DROP TABLE IF EXISTS `order_items`;
DROP TABLE IF EXISTS `cart_items`;
DROP TABLE IF EXISTS `listing_variants`;
DROP TABLE IF EXISTS `reviews`;
DROP TABLE IF EXISTS `product_images`;
DROP TABLE IF EXISTS `listings`;
DROP TABLE IF EXISTS `products`;
DROP TABLE IF EXISTS `orders`;
DROP TABLE IF EXISTS `carts`;
DROP TABLE IF EXISTS `users`;
DROP TABLE IF EXISTS `categories`;
SET FOREIGN_KEY_CHECKS = 1;


CREATE TABLE categories (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_categories_name ON categories (name);


CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	username VARCHAR(60) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE UNIQUE INDEX ix_users_username ON users (username);


CREATE TABLE carts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE UNIQUE INDEX ix_carts_user_id ON carts (user_id);


CREATE TABLE orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	customer_id INTEGER NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	subtotal NUMERIC(10, 2) NOT NULL, 
	total NUMERIC(10, 2) NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES users (id), 
	FOREIGN KEY(vendor_id) REFERENCES users (id)
);
CREATE INDEX ix_orders_customer_id ON orders (customer_id);
CREATE INDEX ix_orders_vendor_id ON orders (vendor_id);


CREATE TABLE products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	title VARCHAR(180) NOT NULL, 
	description TEXT NOT NULL, 
	warranty_months INTEGER, 
	category_id INTEGER, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(category_id) REFERENCES categories (id)
);
CREATE INDEX ix_products_title ON products (title);


CREATE TABLE listings (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	product_id INTEGER NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	price NUMERIC(10, 2) NOT NULL, 
	old_price NUMERIC(10, 2), 
	discount_ends_at DATETIME, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(vendor_id) REFERENCES users (id)
);
CREATE INDEX ix_listings_product_id ON listings (product_id);
CREATE INDEX ix_listings_vendor_id ON listings (vendor_id);


CREATE TABLE product_images (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	product_id INTEGER NOT NULL, 
	url VARCHAR(500) NOT NULL, 
	sort_order INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_product_images_product_id ON product_images (product_id);


CREATE TABLE reviews (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	product_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	rating INTEGER NOT NULL, 
	title VARCHAR(120), 
	body TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_review_product_user UNIQUE (product_id, user_id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_reviews_product_id ON reviews (product_id);
CREATE INDEX ix_reviews_user_id ON reviews (user_id);


CREATE TABLE listing_variants (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	listing_id INTEGER NOT NULL, 
	color VARCHAR(60), 
	size VARCHAR(60), 
	inventory INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES listings (id)
);
CREATE INDEX ix_listing_variants_listing_id ON listing_variants (listing_id);


CREATE TABLE cart_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	cart_id INTEGER NOT NULL, 
	listing_variant_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_cart_variant UNIQUE (cart_id, listing_variant_id), 
	FOREIGN KEY(cart_id) REFERENCES carts (id), 
	FOREIGN KEY(listing_variant_id) REFERENCES listing_variants (id)
);
CREATE INDEX ix_cart_items_cart_id ON cart_items (cart_id);
CREATE INDEX ix_cart_items_listing_variant_id ON cart_items (listing_variant_id);


CREATE TABLE order_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	listing_variant_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price NUMERIC(10, 2) NOT NULL, 
	line_total NUMERIC(10, 2) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(listing_variant_id) REFERENCES listing_variants (id)
);
CREATE INDEX ix_order_items_listing_variant_id ON order_items (listing_variant_id);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);


CREATE TABLE complaints (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	order_item_id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	admin_id INTEGER, 
	status VARCHAR(30) NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	demand VARCHAR(20) NOT NULL, 
	reason VARCHAR(60) NOT NULL, 
	description TEXT NOT NULL, 
	resolution_note TEXT, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_complaint_order_item UNIQUE (order_item_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(order_item_id) REFERENCES order_items (id), 
	FOREIGN KEY(customer_id) REFERENCES users (id), 
	FOREIGN KEY(vendor_id) REFERENCES users (id), 
	FOREIGN KEY(admin_id) REFERENCES users (id)
);
CREATE INDEX ix_complaints_admin_id ON complaints (admin_id);
CREATE INDEX ix_complaints_customer_id ON complaints (customer_id);
CREATE INDEX ix_complaints_order_id ON complaints (order_id);
CREATE INDEX ix_complaints_order_item_id ON complaints (order_item_id);
CREATE INDEX ix_complaints_vendor_id ON complaints (vendor_id);


CREATE TABLE chat_threads (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	kind VARCHAR(20) NOT NULL, 
	order_id INTEGER, 
	complaint_id INTEGER, 
	customer_id INTEGER NOT NULL, 
	vendor_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_chat_thread_kind_target CHECK ((kind = 'order' AND order_id IS NOT NULL AND complaint_id IS NULL) OR (kind = 'complaint' AND complaint_id IS NOT NULL AND order_id IS NULL) OR (kind = 'direct' AND order_id IS NULL AND complaint_id IS NULL)), 
	CONSTRAINT uq_chat_thread_order UNIQUE (kind, order_id), 
	CONSTRAINT uq_chat_thread_complaint UNIQUE (kind, complaint_id), 
	CONSTRAINT uq_chat_thread_direct_pair UNIQUE (kind, customer_id, vendor_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(complaint_id) REFERENCES complaints (id), 
	FOREIGN KEY(customer_id) REFERENCES users (id), 
	FOREIGN KEY(vendor_id) REFERENCES users (id)
);
CREATE INDEX ix_chat_threads_complaint_id ON chat_threads (complaint_id);
CREATE INDEX ix_chat_threads_customer_id ON chat_threads (customer_id);
CREATE INDEX ix_chat_threads_order_id ON chat_threads (order_id);
CREATE INDEX ix_chat_threads_vendor_id ON chat_threads (vendor_id);


CREATE TABLE chat_messages (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	thread_id INTEGER NOT NULL, 
	sender_id INTEGER NOT NULL, 
	body TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(thread_id) REFERENCES chat_threads (id), 
	FOREIGN KEY(sender_id) REFERENCES users (id)
);
CREATE INDEX ix_chat_messages_sender_id ON chat_messages (sender_id);
CREATE INDEX ix_chat_messages_thread_id ON chat_messages (thread_id);
