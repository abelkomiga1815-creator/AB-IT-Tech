package com.abittech.platform.project.entity;

/**
 * The status of a project stage milestone. Only {@link #COMPLETED} counts toward
 * the overall completion percentage.
 */
public enum MilestoneStatus {
    PENDING,
    IN_PROGRESS,
    COMPLETED
}
