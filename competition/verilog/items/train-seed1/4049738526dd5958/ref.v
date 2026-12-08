module engine_255734 (
    input [1:0] addr,
    input ena,
    output reg [3:0] lines
);
  always @* begin
    lines = 4'd0;
    if (ena) lines[addr] = 1'b1;
  end
endmodule
