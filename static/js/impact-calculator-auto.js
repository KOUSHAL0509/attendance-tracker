// SMART ATTENDANCE IMPACT CALCULATOR - AUTO COUNT SUBJECTS
class SmartAttendanceCalculator {
    constructor(coursesData) {
        this.courses = coursesData;
        this.numSubjects = coursesData.length;
        this.analyze();
    }
    analyze() {
        this.totalAttended = this.courses.reduce((sum, c) => sum + c.attended, 0);
        this.totalConducted = this.courses.reduce((sum, c) => sum + c.conducted, 0);
        this.currentOverallPercent = (this.totalAttended / this.totalConducted) * 100;
        this.impactAnalysis = this.courses.map(course => {
            const currentPercent = (course.attended / course.conducted) * 100;
            const impactPerClass = 100 / (this.numSubjects * course.conducted);
            const newOverallIfAttend = ((this.totalAttended + 1) / (this.totalConducted + 1)) * 100;
            const percentageIncrease = newOverallIfAttend - this.currentOverallPercent;
            let priority, color;
            if (currentPercent < 50) { priority = 'CRITICAL'; color = 'red'; }
            else if (currentPercent < 70) { priority = 'HIGH'; color = 'orange'; }
            else if (currentPercent < 75) { priority = 'MEDIUM'; color = 'yellow'; }
            else { priority = 'LOW'; color = 'green'; }
            return {
                code: course.code,
                name: course.name || course.code,
                attended: course.attended,
                conducted: course.conducted,
                currentPercent: Math.round(currentPercent * 100) / 100,
                impactPerClass: Math.round(impactPerClass * 100) / 100,
                percentageIncrease: Math.round(percentageIncrease * 100) / 100,
                newOverallIfAttend: Math.round(newOverallIfAttend * 100) / 100,
                priority: priority,
                color: color,
                importanceScore: impactPerClass * (100 - currentPercent) / 100
            };
        });
        this.impactAnalysis.sort((a, b) => b.importanceScore - a.importanceScore);
    }
    getAnalysis() {
        return {
            currentOverallPercent: Math.round(this.currentOverallPercent * 100) / 100,
            numSubjects: this.numSubjects,
            courses: this.impactAnalysis,
            averageImpact: Math.round((this.impactAnalysis.reduce((sum, c) => sum + c.impactPerClass, 0) / this.impactAnalysis.length) * 100) / 100,
            mostImportantClass: this.impactAnalysis[0],
            criticalClasses: this.impactAnalysis.filter(c => c.priority === 'CRITICAL'),
            highClasses: this.impactAnalysis.filter(c => c.priority === 'HIGH')
        };
    }
}
