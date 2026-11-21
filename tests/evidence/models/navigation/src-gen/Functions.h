
#ifndef ROBOCALC_FUNCTIONS_H_
#define ROBOCALC_FUNCTIONS_H_

#include "DataTypes.h"
#include <vector>
#include <set>

namespace robocalc
{
	namespace functions
	{
		std::vector<> bconcat(std::vector<> seq1, std::vector<> seq2);
		SpinConfig SpinConfig_init();
		std::vector<std::tuple<, >> zipSeqs(std::vector<> seq1, std::vector<> seq2);
		int round(double x);
		double real(unsigned int x);
		bool hasMaxReal(std::vector<double> a);
		BoolLidarMask orBoolLidarMasks(BoolLidarMask mask1, BoolLidarMask mask2);
		double maxReal(std::vector<double> a);
		LaserScan LaserScan_init();
		ProbLidarMask laserScanToMask(LaserScan scan);
		double maskDist(BoolLidarMask mask1, BoolLidarMask mask2);
		double minReal(std::vector<double> a);
		BoolLidarMask andBoolLidarMasks(BoolLidarMask mask1, BoolLidarMask mask2);
		 foldSeq( f, std::vector<> seq,  init);
		ProbLidarMask combineProbLidarMasks( f, ProbLidarMask mask1, ProbLidarMask mask2);
		std::vector<BoolLidarMask> maskRotations(int n, BoolLidarMask mask);
		ProbLidarMask addProbLidarMasks(ProbLidarMask mask1, ProbLidarMask mask2);
		unsigned int length(std::vector<> seq);
		ProbLidarMask divProbLidarMask(double x, ProbLidarMask mask);
		ProbLidarMask ProbLidarMask_init();
		BoolLidarMask mapMask( f, ProbLidarMask mask);
		std::vector<> rotateSeq(std::vector<> s, int n);
		bool hasMinReal(std::vector<double> a);
		std::vector<double> rangeStep(double x, double y, double step);
		ProbLidarMask subProbLidarMasks(ProbLidarMask mask1, ProbLidarMask mask2);
		BoolLidarMask combineBoolLidarMasks( f, BoolLidarMask mask1, BoolLidarMask mask2);
		std::vector<> mapSeq( f, std::vector<> seq);
		BoolLidarMask BoolLidarMask_init();
		std::vector<double> zipWithSeqsReal( f, std::vector<double> seq1, std::vector<double> seq2);
		
		template<typename T>
		std::set<T> set_union(std::set<T> s1, std::set<T> s2)
		{
			std::set<T> ret;
			ret.insert(s1.begin(), s1.end());
			ret.insert(s2.begin(), s2.end());
			return ret;
		}
		
		template<typename T>
		unsigned int size(std::set<T> s)
		{
			return s.size();
		}
	}
}

#endif
