
#ifndef ROBOCALC_FUNCTIONS_H_
#define ROBOCALC_FUNCTIONS_H_

#include "DataTypes.h"
#include <vector>
#include <set>

namespace robocalc
{
	namespace functions
	{
		 foldSeq( f, std::vector<> seq,  init);
		double minReal(std::vector<double> a);
		std::vector<std::tuple<, >> zipSeqs(std::vector<> seq1, std::vector<> seq2);
		double real(unsigned int x);
		bool hasMaxReal(std::vector<double> a);
		int round(double x);
		bool hasMinReal(std::vector<double> a);
		std::vector<> mapSeq( f, std::vector<> seq);
		std::vector<> rotateSeq(std::vector<> seq, int n);
		std::vector<double> rangeStep(double x, double y, double step);
		double maxReal(std::vector<double> a);
		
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
