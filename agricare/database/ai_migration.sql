USE agricare;

DROP TABLE IF EXISTS ai_predictions;

CREATE TABLE ai_predictions (
    prediction_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id INT UNSIGNED NOT NULL UNIQUE,
    predicted_disease VARCHAR(150) NOT NULL,
    confidence_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    agent_draft_advice TEXT NOT NULL,
    approval_status ENUM('Pending Approval', 'Approved', 'Rejected') NOT NULL DEFAULT 'Pending Approval',
    reviewer_notes TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_ai_pred_report
        FOREIGN KEY (report_id) REFERENCES reports(report_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;