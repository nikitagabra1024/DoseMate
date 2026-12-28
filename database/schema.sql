-- DoseMate MySQL Schema
-- Verified against live dosemate_db tables, relationships, constraints, and indexes.

CREATE DATABASE IF NOT EXISTS dosemate_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE dosemate_db;

-- users
CREATE TABLE IF NOT EXISTS `users` (
  `user_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `phone` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `password_hash` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `account_type` enum('ADMIN','PATIENT','CAREGIVER') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PATIENT',
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- patient_profiles
CREATE TABLE IF NOT EXISTS `patient_profiles` (
  `profile_id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `date_of_birth` date DEFAULT NULL,
  `gender` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `preferred_language` enum('ENGLISH','HINDI','MARATHI') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'ENGLISH',
  `address` text COLLATE utf8mb4_unicode_ci,
  `emergency_contact_name` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `emergency_contact_phone` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `timezone` varchar(64) COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'Asia/Kolkata',
  PRIMARY KEY (`profile_id`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `fk_patient_profiles_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- caregiver_connections
CREATE TABLE IF NOT EXISTS `caregiver_connections` (
  `connection_id` int NOT NULL AUTO_INCREMENT,
  `patient_id` int NOT NULL,
  `caregiver_id` int NOT NULL,
  `invited_by` int NOT NULL,
  `status` enum('PENDING','APPROVED','REJECTED','REVOKED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PENDING',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `approved_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`connection_id`),
  UNIQUE KEY `uq_patient_caregiver` (`patient_id`,`caregiver_id`),
  KEY `fk_connection_invited_by` (`invited_by`),
  KEY `idx_patient_status` (`patient_id`,`status`),
  KEY `idx_caregiver_status` (`caregiver_id`,`status`),
  CONSTRAINT `fk_connection_caregiver` FOREIGN KEY (`caregiver_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_connection_invited_by` FOREIGN KEY (`invited_by`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_connection_patient` FOREIGN KEY (`patient_id`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- consent_records
CREATE TABLE IF NOT EXISTS `consent_records` (
  `consent_id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `grantee_user_id` int DEFAULT NULL,
  `consent_type` enum('PHONE_USAGE','REMINDER_CHANNEL','CAREGIVER_NOTIFICATIONS','CAREGIVER_ACCESS') COLLATE utf8mb4_unicode_ci NOT NULL,
  `channel` enum('IN_APP','WEB_PUSH','SMS','EMAIL','NONE') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `status` enum('GRANTED','DECLINED','WITHDRAWN') COLLATE utf8mb4_unicode_ci NOT NULL,
  `notice_version` varchar(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `granted_at` timestamp NULL DEFAULT NULL,
  `withdrawn_at` timestamp NULL DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`consent_id`),
  KEY `fk_consent_user` (`user_id`),
  KEY `fk_consent_grantee` (`grantee_user_id`),
  CONSTRAINT `fk_consent_grantee` FOREIGN KEY (`grantee_user_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_consent_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- admin_audit_logs
CREATE TABLE IF NOT EXISTS `admin_audit_logs` (
  `log_id` int NOT NULL AUTO_INCREMENT,
  `admin_user_id` int NOT NULL,
  `action` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `entity_type` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `entity_id` int DEFAULT NULL,
  `target_user_id` int DEFAULT NULL,
  `details` json DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`log_id`),
  KEY `fk_audit_admin` (`admin_user_id`),
  KEY `fk_audit_target_user` (`target_user_id`),
  CONSTRAINT `fk_audit_admin` FOREIGN KEY (`admin_user_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_audit_target_user` FOREIGN KEY (`target_user_id`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- medical_reports
CREATE TABLE IF NOT EXISTS `medical_reports` (
  `report_id` int NOT NULL AUTO_INCREMENT,
  `patient_id` int NOT NULL,
  `uploaded_by` int NOT NULL,
  `file_name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file_path` varchar(500) COLLATE utf8mb4_unicode_ci NOT NULL,
  `file_type` enum('PDF','JPG','JPEG','PNG') COLLATE utf8mb4_unicode_ci NOT NULL,
  `report_date` date DEFAULT NULL,
  `report_type` enum('LAB_REPORT','PRESCRIPTION','OTHER') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'OTHER',
  `processing_status` enum('UPLOADED','PROCESSING','NEEDS_REVIEW','VERIFIED','FAILED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'UPLOADED',
  `uploaded_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`report_id`),
  KEY `fk_report_patient` (`patient_id`),
  KEY `fk_report_uploader` (`uploaded_by`),
  CONSTRAINT `fk_report_patient` FOREIGN KEY (`patient_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_report_uploader` FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- report_extractions
CREATE TABLE IF NOT EXISTS `report_extractions` (
  `extraction_id` int NOT NULL AUTO_INCREMENT,
  `report_id` int NOT NULL,
  `extracted_text` longtext COLLATE utf8mb4_unicode_ci,
  `extraction_engine` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `confidence_score` decimal(5,2) DEFAULT NULL,
  `extraction_status` enum('PENDING','COMPLETED','NEEDS_REVIEW','FAILED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PENDING',
  `extracted_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`extraction_id`),
  UNIQUE KEY `report_id` (`report_id`),
  CONSTRAINT `fk_extraction_report` FOREIGN KEY (`report_id`) REFERENCES `medical_reports` (`report_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- report_test_results
CREATE TABLE IF NOT EXISTS `report_test_results` (
  `result_id` int NOT NULL AUTO_INCREMENT,
  `report_id` int NOT NULL,
  `test_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `test_value` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `numeric_value` decimal(12,4) DEFAULT NULL,
  `unit` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reference_range` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `confidence_score` decimal(5,2) DEFAULT NULL,
  `verification_status` enum('PENDING','CONFIRMED','NEEDS_REVIEW') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PENDING',
  `verified_by` int DEFAULT NULL,
  `verified_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`result_id`),
  KEY `fk_test_result_report` (`report_id`),
  KEY `fk_test_result_verifier` (`verified_by`),
  CONSTRAINT `fk_test_result_report` FOREIGN KEY (`report_id`) REFERENCES `medical_reports` (`report_id`) ON DELETE CASCADE,
  CONSTRAINT `fk_test_result_verifier` FOREIGN KEY (`verified_by`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- extracted_medicines
CREATE TABLE IF NOT EXISTS `extracted_medicines` (
  `extracted_medicine_id` int NOT NULL AUTO_INCREMENT,
  `report_id` int NOT NULL,
  `medicine_name` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `dosage` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `frequency` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `instructions` text COLLATE utf8mb4_unicode_ci,
  `confidence_score` decimal(5,2) DEFAULT NULL,
  `verification_status` enum('PENDING','CONFIRMED','NEEDS_REVIEW','REJECTED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PENDING',
  `confirmed_by` int DEFAULT NULL,
  `confirmed_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`extracted_medicine_id`),
  KEY `fk_extracted_medicine_report` (`report_id`),
  KEY `fk_extracted_medicine_confirmer` (`confirmed_by`),
  CONSTRAINT `fk_extracted_medicine_confirmer` FOREIGN KEY (`confirmed_by`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_extracted_medicine_report` FOREIGN KEY (`report_id`) REFERENCES `medical_reports` (`report_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- report_explanations
CREATE TABLE IF NOT EXISTS `report_explanations` (
  `explanation_id` int NOT NULL AUTO_INCREMENT,
  `report_id` int NOT NULL,
  `language_code` enum('EN','HI','MR') COLLATE utf8mb4_unicode_ci NOT NULL,
  `summary` text COLLATE utf8mb4_unicode_ci,
  `explanation` text COLLATE utf8mb4_unicode_ci,
  `safety_note` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`explanation_id`),
  KEY `fk_explanation_report` (`report_id`),
  CONSTRAINT `fk_explanation_report` FOREIGN KEY (`report_id`) REFERENCES `medical_reports` (`report_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- medicines
CREATE TABLE IF NOT EXISTS `medicines` (
  `medicine_id` int NOT NULL AUTO_INCREMENT,
  `patient_id` int NOT NULL,
  `source_report_id` int DEFAULT NULL,
  `source_extracted_medicine_id` int DEFAULT NULL,
  `medicine_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `medicine_form` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `instructions` text COLLATE utf8mb4_unicode_ci,
  `status` enum('ACTIVE','PAUSED','COMPLETED','STOPPED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'ACTIVE',
  `confirmed_by` int NOT NULL,
  `confirmed_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`medicine_id`),
  UNIQUE KEY `source_extracted_medicine_id` (`source_extracted_medicine_id`),
  KEY `fk_medicine_patient` (`patient_id`),
  KEY `fk_medicine_source_report` (`source_report_id`),
  KEY `fk_medicine_confirmer` (`confirmed_by`),
  CONSTRAINT `fk_medicine_confirmer` FOREIGN KEY (`confirmed_by`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_medicine_extracted` FOREIGN KEY (`source_extracted_medicine_id`) REFERENCES `extracted_medicines` (`extracted_medicine_id`),
  CONSTRAINT `fk_medicine_patient` FOREIGN KEY (`patient_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `fk_medicine_source_report` FOREIGN KEY (`source_report_id`) REFERENCES `medical_reports` (`report_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- medicine_schedules
CREATE TABLE IF NOT EXISTS `medicine_schedules` (
  `schedule_id` int NOT NULL AUTO_INCREMENT,
  `medicine_id` int NOT NULL,
  `dosage` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `frequency` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `time_of_day` enum('MORNING','AFTERNOON','NIGHT') COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `scheduled_time` time NOT NULL,
  `start_date` date NOT NULL,
  `end_date` date DEFAULT NULL,
  `is_enabled` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`schedule_id`),
  KEY `fk_schedule_medicine` (`medicine_id`),
  CONSTRAINT `fk_schedule_medicine` FOREIGN KEY (`medicine_id`) REFERENCES `medicines` (`medicine_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- reminders
CREATE TABLE IF NOT EXISTS `reminders` (
  `reminder_id` int NOT NULL AUTO_INCREMENT,
  `schedule_id` int NOT NULL,
  `due_at` datetime NOT NULL,
  `status` enum('PENDING','TAKEN','SNOOZED','SKIPPED','MISSED') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'PENDING',
  `snoozed_until` datetime DEFAULT NULL,
  `action_at` datetime DEFAULT NULL,
  `notification_sent_at` datetime DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`reminder_id`),
  UNIQUE KEY `uq_schedule_due` (`schedule_id`,`due_at`),
  KEY `idx_reminder_due_status` (`status`,`due_at`),
  CONSTRAINT `fk_reminder_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `medicine_schedules` (`schedule_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- reminder_events
CREATE TABLE IF NOT EXISTS `reminder_events` (
  `event_id` int NOT NULL AUTO_INCREMENT,
  `reminder_id` int NOT NULL,
  `action` enum('TAKEN','SNOOZED','SKIPPED','MARKED_MISSED') COLLATE utf8mb4_unicode_ci NOT NULL,
  `action_by` int NOT NULL,
  `action_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `notes` text COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`event_id`),
  KEY `fk_event_reminder` (`reminder_id`),
  KEY `fk_event_user` (`action_by`),
  CONSTRAINT `fk_event_reminder` FOREIGN KEY (`reminder_id`) REFERENCES `reminders` (`reminder_id`) ON DELETE CASCADE,
  CONSTRAINT `fk_event_user` FOREIGN KEY (`action_by`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- push_subscriptions
CREATE TABLE IF NOT EXISTS `push_subscriptions` (
  `subscription_id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `endpoint` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `p256dh_key` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `auth_key` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`subscription_id`),
  KEY `fk_push_subscription_user` (`user_id`),
  CONSTRAINT `fk_push_subscription_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
