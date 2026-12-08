module cell_22abf0 (
    input clk,
    input reset_n,
    input enable,
    input ld,
    input [5:0] data,
    output reg [5:0] state
);
  always @(posedge clk) begin
    if (!reset_n) state <= 6'd55;
    else if (ld) state <= data;
    else if (enable) state <= {state[0], state[5:1]} ^ ({6{state[0]}} & 6'b000010);
  end
endmodule
