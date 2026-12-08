module core_923cd6 (
    input clk,
    input reset,
    input enable,
    output reg [8:0] state
);
  always @(posedge clk) begin
    if (reset) state <= 9'd202;
    else if (enable) state <= {state[7:0], state[8]} ^ ({9{state[8]}} & 9'b000000010);
  end
endmodule
