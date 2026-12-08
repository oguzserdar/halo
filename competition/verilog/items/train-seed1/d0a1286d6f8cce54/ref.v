module cell_ad80ab (
    input clk,
    input reset,
    input enable,
    output reg [8:0] state
);
  always @(posedge clk) begin
    if (reset) state <= 9'd282;
    else if (enable) state <= {state[7:0], state[8]} ^ ({9{state[8]}} & 9'b001010010);
  end
endmodule
