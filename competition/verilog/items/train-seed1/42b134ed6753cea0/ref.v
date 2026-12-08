module engine_0f1306 (
    input clk,
    input rst,
    input en,
    input din,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 6'd0;
    else if (en) q <= {q[4:0], din};
  end
endmodule
