-- DoseMate SQL Backup (2026-12-28T20:29:07.921281)
-- Database: dosemate_db
SET FOREIGN_KEY_CHECKS=0;

DROP TABLE IF EXISTS `admin_audit_logs`;
CREATE TABLE `admin_audit_logs` (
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
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `admin_audit_logs` (`log_id`, `admin_user_id`, `action`, `entity_type`, `entity_id`, `target_user_id`, `details`, `created_at`) VALUES (1, 3, 'REVIEW_USER_ACCOUNT', 'USER', 1, 1, '{"reason": "Routine account review", "status": "Completed"}', '2026-12-28 15:07:14');

DROP TABLE IF EXISTS `caregiver_connections`;
CREATE TABLE `caregiver_connections` (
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
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `caregiver_connections` (`connection_id`, `patient_id`, `caregiver_id`, `invited_by`, `status`, `created_at`, `approved_at`) VALUES (1, 1, 2, 1, 'APPROVED', '2026-12-28 15:06:25', '2026-12-28 15:06:25');

DROP TABLE IF EXISTS `consent_records`;
CREATE TABLE `consent_records` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `consent_records` (`consent_id`, `user_id`, `grantee_user_id`, `consent_type`, `channel`, `status`, `notice_version`, `granted_at`, `withdrawn_at`, `created_at`) VALUES (1, 1, 2, 'CAREGIVER_ACCESS', NULL, 'GRANTED', 'v1.0', '2026-12-28 15:07:02', NULL, '2026-12-28 15:07:02');

DROP TABLE IF EXISTS `extracted_medicines`;
CREATE TABLE `extracted_medicines` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `extracted_medicines` (`extracted_medicine_id`, `report_id`, `medicine_name`, `dosage`, `frequency`, `instructions`, `confidence_score`, `verification_status`, `confirmed_by`, `confirmed_at`) VALUES (1, 1, 'Paracetamol', '500 mg', 'Twice daily', 'After food', '94.50', 'CONFIRMED', 1, '2026-12-28 15:08:51');

DROP TABLE IF EXISTS `medical_reports`;
CREATE TABLE `medical_reports` (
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
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `medical_reports` (`report_id`, `patient_id`, `uploaded_by`, `file_name`, `file_path`, `file_type`, `report_date`, `report_type`, `processing_status`, `uploaded_at`) VALUES (1, 1, 1, 'rahul_blood_report.pdf', 'backend/uploads/rahul_blood_report.pdf', 'PDF', '2026-12-20', 'LAB_REPORT', 'PROCESSING', '2026-12-28 15:07:24');
INSERT INTO `medical_reports` (`report_id`, `patient_id`, `uploaded_by`, `file_name`, `file_path`, `file_type`, `report_date`, `report_type`, `processing_status`, `uploaded_at`) VALUES (2, 1, 1, 'DoseMate_Synthetic_Medical_Report.pdf', 'uploads\\7f1face5a972467c9ef9b0f37b8891ba.pdf', 'PDF', NULL, 'LAB_REPORT', 'UPLOADED', '2026-12-28 19:00:11');

DROP TABLE IF EXISTS `medicine_schedules`;
CREATE TABLE `medicine_schedules` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `medicine_schedules` (`schedule_id`, `medicine_id`, `dosage`, `frequency`, `time_of_day`, `scheduled_time`, `start_date`, `end_date`, `is_enabled`, `created_at`) VALUES (1, 1, '500 mg', 'Twice daily', 'MORNING', '8:00:00', '2026-12-29', NULL, 1, '2026-12-28 15:09:13');

DROP TABLE IF EXISTS `medicines`;
CREATE TABLE `medicines` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `medicines` (`medicine_id`, `patient_id`, `source_report_id`, `source_extracted_medicine_id`, `medicine_name`, `medicine_form`, `instructions`, `status`, `confirmed_by`, `confirmed_at`, `created_at`) VALUES (1, 1, 1, 1, 'Paracetamol', 'Tablet', 'After food', 'ACTIVE', 1, '2026-12-28 15:08:56', '2026-12-28 15:08:56');

DROP TABLE IF EXISTS `patient_profiles`;
CREATE TABLE `patient_profiles` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `patient_profiles` (`profile_id`, `user_id`, `date_of_birth`, `gender`, `preferred_language`, `address`, `emergency_contact_name`, `emergency_contact_phone`, `timezone`) VALUES (1, 1, '1960-05-15', 'Male', 'ENGLISH', 'Mumbai, Maharashtra', 'Amit Sharma', '9000000002', 'Asia/Kolkata');

DROP TABLE IF EXISTS `push_subscriptions`;
CREATE TABLE `push_subscriptions` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `push_subscriptions` (`subscription_id`, `user_id`, `endpoint`, `p256dh_key`, `auth_key`, `is_active`, `created_at`) VALUES (1, 1, 'https://example.com/demo-push-endpoint', 'dummy_p256dh_key_for_testing', 'dummy_auth_key_for_testing', 1, '2026-12-28 15:10:16');

DROP TABLE IF EXISTS `reminder_events`;
CREATE TABLE `reminder_events` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `reminder_events` (`event_id`, `reminder_id`, `action`, `action_by`, `action_at`, `notes`) VALUES (1, 1, 'TAKEN', 1, '2026-12-28 15:09:48', 'Marked as taken by the patient for database testing.');

DROP TABLE IF EXISTS `reminders`;
CREATE TABLE `reminders` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `reminders` (`reminder_id`, `schedule_id`, `due_at`, `status`, `snoozed_until`, `action_at`, `notification_sent_at`, `created_at`) VALUES (1, 1, '2026-12-29 08:00:00', 'TAKEN', NULL, '2026-12-28 15:09:44', NULL, '2026-12-28 15:09:29');

DROP TABLE IF EXISTS `report_explanations`;
CREATE TABLE `report_explanations` (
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
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `report_explanations` (`explanation_id`, `report_id`, `language_code`, `summary`, `explanation`, `safety_note`, `created_at`) VALUES (1, 1, 'EN', 'This report contains three blood test results.', 'The report lists Hemoglobin as 12.5 g/dL, Glucose as 95 mg/dL and Cholesterol as 180 mg/dL. These are the values recorded in the uploaded report.', 'This is a simplified description, not a diagnosis. Discuss the results with your doctor for medical interpretation.', '2026-12-28 15:08:37');

DROP TABLE IF EXISTS `report_extractions`;
CREATE TABLE `report_extractions` (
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
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `report_extractions` (`extraction_id`, `report_id`, `extracted_text`, `extraction_engine`, `confidence_score`, `extraction_status`, `extracted_at`) VALUES (1, 1, 'Hemoglobin: 12.5 g/dL\nGlucose: 95 mg/dL\nCholesterol: 180 mg/dL', 'Tesseract OCR', '96.50', 'COMPLETED', '2026-12-28 15:07:45');

DROP TABLE IF EXISTS `report_test_results`;
CREATE TABLE `report_test_results` (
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
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `report_test_results` (`result_id`, `report_id`, `test_name`, `test_value`, `numeric_value`, `unit`, `reference_range`, `confidence_score`, `verification_status`, `verified_by`, `verified_at`) VALUES (1, 1, 'Hemoglobin', '12.5', '12.5000', 'g/dL', '12-16', '96.50', 'PENDING', NULL, NULL);
INSERT INTO `report_test_results` (`result_id`, `report_id`, `test_name`, `test_value`, `numeric_value`, `unit`, `reference_range`, `confidence_score`, `verification_status`, `verified_by`, `verified_at`) VALUES (2, 1, 'Glucose', '95', '95.0000', 'mg/dL', '70-100', '97.00', 'PENDING', NULL, NULL);
INSERT INTO `report_test_results` (`result_id`, `report_id`, `test_name`, `test_value`, `numeric_value`, `unit`, `reference_range`, `confidence_score`, `verification_status`, `verified_by`, `verified_at`) VALUES (3, 1, 'Cholesterol', '180', '180.0000', 'mg/dL', 'Below 200', '95.50', 'PENDING', NULL, NULL);

DROP TABLE IF EXISTS `users`;
CREATE TABLE `users` (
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
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `users` (`user_id`, `full_name`, `email`, `phone`, `password_hash`, `account_type`, `is_active`, `created_at`, `updated_at`) VALUES (1, 'Rahul Sharma', 'rahul.test@example.com', '9000000001', 'dummy_hash_patient', 'PATIENT', 1, '2026-12-28 15:03:32', '2026-12-28 15:03:32');
INSERT INTO `users` (`user_id`, `full_name`, `email`, `phone`, `password_hash`, `account_type`, `is_active`, `created_at`, `updated_at`) VALUES (2, 'Amit Sharma', 'amit.test@example.com', '9000000002', 'dummy_hash_caregiver', 'CAREGIVER', 1, '2026-12-28 15:03:32', '2026-12-28 15:03:32');
INSERT INTO `users` (`user_id`, `full_name`, `email`, `phone`, `password_hash`, `account_type`, `is_active`, `created_at`, `updated_at`) VALUES (3, 'DoseMate Admin', 'admin.test@example.com', '9000000003', 'dummy_hash_admin', 'ADMIN', 1, '2026-12-28 15:03:32', '2026-12-28 15:03:32');
INSERT INTO `users` (`user_id`, `full_name`, `email`, `phone`, `password_hash`, `account_type`, `is_active`, `created_at`, `updated_at`) VALUES (4, 'Priya Sharma', 'priya.test@example.com', '9000000010', '$argon2id$v=19$m=65536,t=3,p=4$BoMI2ViVhlSmtK4dYJlzIw$nKjAp2vGD0SsXEGPoTs7BvNMhHl6RQvIkSIYUG/1Tp4', 'PATIENT', 1, '2026-12-28 16:19:25', '2026-12-28 16:19:25');

SET FOREIGN_KEY_CHECKS=1;