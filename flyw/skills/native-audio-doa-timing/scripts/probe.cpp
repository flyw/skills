// Offline diagnostic: runs repository DSP unchanged; exposes state for observation only.
#include <algorithm>
#include <array>
#include <atomic>
#include <complex>
#include <condition_variable>
#include <deque>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <limits>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#define private public
#include "app/src/main/cpp/dsp/doa_engine.h"
#undef private
#include "probe_config.h"

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    DoaEngine e;
    if (!configureEngine(e)) return 3;
    std::ifstream input(argv[1],std::ios::binary);
    std::ofstream csv(argv[2]);
    std::ofstream pcm(argv[3],std::ios::binary);
    if (!input || !csv || !pcm) return 5;
    csv << "frame,time,rms_hp,floor,energy_active,coherence,preliminary,harmonicity,echo,spatial_angle,bands,crest,pcm_rms,angle,global_angle,global_speech,global_confidence,emit_input_end,latency_ms,global_available,incomplete_lookahead\n";
    struct Row { double rms,floor; bool energy; double coherence; bool preliminary; double harmonicity; bool echo; double spatial; int bands; bool crest; };
    std::vector<Row> rows;
    auto drain=[&] {
        SessionOutputFrame f;
        while(e.getSessionResult("probe",&f)) {
            size_t i=f.sequence-1;
            const auto& r=rows.at(i);
            float metrics[7]{};
            bool global_available=e.getLatestResult(nullptr,metrics) && static_cast<uint64_t>(metrics[5])==f.sequence;
            csv << i << ',' << i*.016 << ',' << r.rms << ',' << r.floor << ',' << r.energy << ',' << r.coherence << ',' << r.preliminary << ',' << r.harmonicity << ',' << r.echo << ',' << r.spatial << ',' << r.bands << ',' << r.crest << ',' << f.volume_rms*32768 << ',' << f.detected_angle_deg << ',' << (global_available?metrics[0]:std::numeric_limits<float>::quiet_NaN()) << ',' << (global_available?metrics[4]:std::numeric_limits<float>::quiet_NaN()) << ',' << (global_available?metrics[1]:std::numeric_limits<float>::quiet_NaN()) << ',' << e.frame_count_*.016 << ',' << f.latency_ms << ',' << global_available << ',' << f.incomplete_lookahead << '\n';
            pcm.write(reinterpret_cast<const char*>(f.pcm.data()),f.pcm.size()*2);
        }
    };
    int16_t frame[256*5];
    while(input.read(reinterpret_cast<char*>(frame),sizeof(frame))) {
        if(!e.processPcmFrame(frame,256*5,5,nullptr,nullptr)) return 4;
        const auto& q=e.lookahead_queue_.back();
        const auto& n=e.noise_estimator_front_;
        const auto& scores=e.srp_engine_front_.getCurrentSpatialScores();
        auto c=q.session_candidates.at(0);
        rows.push_back({q.max_rms,q.noise_floor_rms,n.energy_vad_active_,*std::max_element(scores,scores+181),q.session_speech_candidate,q.harmonicity,e.aec_front_.isEchoActive(),c.angle,c.supporting_bands,c.full_band_crest});
        drain();
    }
    if (input.gcount() != 0) return 6;
    e.flushLookaheadQueue();drain();
    if (!csv || !pcm) return 7;
    return 0;
}
